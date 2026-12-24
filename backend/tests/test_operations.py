"""Exercise real ASGI handling, SQLite and a local OTLP/gRPC trace receiver."""

import asyncio
from concurrent.futures import ThreadPoolExecutor

import grpc
import httpx
import pytest
from fastapi.testclient import TestClient
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2 as messages
from opentelemetry.proto.collector.trace.v1 import trace_service_pb2_grpc as service

import cache_manager as cache
import http_limits
import main
import telemetry


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "DB_PATH", tmp_path / "workbench.sqlite")
    monkeypatch.setattr(main, "_recent", main.deque(maxlen=512))
    return TestClient(main.app)


def test_declared_limit_and_cors(client):
    r = client.post(
        "/api/analyze",
        content=b"{}",
        headers={"Content-Length": "9" * 5000, "Origin": "http://localhost:3001"},
    )
    assert r.status_code == 413
    assert r.headers["access-control-expose-headers"] == "X-Request-ID"
    assert len(r.headers["x-request-id"]) == 32
    assert (
        client.post(
            "/api/analyze", content=b"{}", headers={"Content-Length": "-1"}
        ).status_code
        == 400
    )
    assert not main._recent


@pytest.mark.asyncio
async def test_chunked_limit_and_deadline(client, monkeypatch):
    async def chunks(extra):
        yield b"{}"
        yield b" " * (http_limits.MAX_BODY - 2)
        if extra:
            yield b"!"
            pytest.fail("Read beyond limit")

    async def slow():
        await asyncio.sleep(1)
        yield b"{}"

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://test"
    ) as api:
        assert (await api.post("/api/analyze", content=chunks(True))).status_code == 413
        assert not main._recent
        assert (
            await api.post("/api/analyze", content=chunks(False))
        ).status_code == 422
        monkeypatch.setattr(http_limits, "BODY_SECONDS", 0.01)
        assert (await api.post("/api/analyze", content=slow())).status_code == 408


@pytest.mark.asyncio
async def test_concurrent_request_ids(client):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://test"
    ) as api:
        results = await asyncio.gather(
            *(
                api.get("/api/health", headers={"x-request-id": "forged"})
                for _ in range(24)
            )
        )
    ids = {r.headers["x-request-id"] for r in results}
    assert len(ids) == 24 and "forged" not in ids


def test_readiness_storage_failure_and_recovery(client, monkeypatch, tmp_path):
    assert client.get("/api/ready").status_code == 200
    with cache.connection() as db:
        db.execute("INSERT INTO snapshots VALUES('saved','lookup',0,'digest',X'01',1)")
    assert client.get("/api/ready").status_code == 200
    with cache.connection() as db:
        assert db.execute("SELECT id, hit FROM snapshots").fetchall() == [("saved", 1)]
        db.execute("BEGIN IMMEDIATE")
        assert client.get("/api/ready").status_code == 503
    assert client.get("/api/ready").status_code == 200
    monkeypatch.setattr(cache, "DB_PATH", tmp_path)
    response = client.get("/api/ready")
    assert response.status_code == 503 and response.json() == {"status": "unavailable"}
    assert client.get("/api/health").status_code == 200
    saved = client.get("/api/analysis/" + "a" * 48)
    assert saved.status_code == 503 and str(tmp_path) not in saved.text
    assert len(saved.headers["x-request-id"]) == 32


@pytest.mark.parametrize("port", ["0", "65536", "collector.example:4317", "-1"])
def test_reject_non_loopback_configuration(monkeypatch, port):
    monkeypatch.setenv("GROUNDWORK_OTLP_PORT", port)
    with pytest.raises(ValueError, match="GROUNDWORK_OTLP_PORT"):
        telemetry.build_provider()


class Receiver(service.TraceServiceServicer):
    def __init__(self):
        self.requests = []
        self.metadata = []

    def Export(self, request, context):
        self.requests.append(request)
        self.metadata.extend(context.invocation_metadata())
        return messages.ExportTraceServiceResponse()


def test_otlp_receiver_stream_error_and_privacy(client, monkeypatch):
    async def fail(*args, **kwargs):
        with telemetry.stage("analysis"):
            raise RuntimeError("SECRET_ERROR")

    monkeypatch.setattr(main.pipeline, "analyze", fail)
    monkeypatch.setenv("OTEL_RESOURCE_ATTRIBUTES", "host.name=SECRET_HOST")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_HEADERS", "authorization=SECRET_KEY")
    receiver = Receiver()
    with ThreadPoolExecutor(max_workers=1) as pool:
        server = grpc.server(pool)
        service.add_TraceServiceServicer_to_server(receiver, server)
        port = server.add_insecure_port("127.0.0.1:0")
        monkeypatch.setenv("GROUNDWORK_OTLP_PORT", str(port))
        server.start()
        tp = telemetry.build_provider()
        try:
            monkeypatch.setattr(telemetry, "_tracer", tp.get_tracer("groundwork"))
            r = client.post(
                "/api/analyze?private=SECRET_QUERY",
                json={"repo_url": "https://github.com/Org/SECRET_BODY"},
            )
            assert r.status_code == 200 and '"code":500' in r.text
            saved = client.get("/api/analysis/" + "a" * 48)
            assert saved.status_code == 410
            assert tp.force_flush(timeout_millis=5000)
        finally:
            tp.shutdown()
            server.stop(0).wait()

    assert receiver.requests
    assert "SECRET" not in str(receiver.metadata)
    assert "SECRET" not in str(receiver.requests) and "a" * 48 not in str(
        receiver.requests
    )
    resources = [rs for req in receiver.requests for rs in req.resource_spans]
    assert all(
        {a.key: a.value.string_value for a in rs.resource.attributes}
        == {"service.name": "groundwork"}
        for rs in resources
    )
    spans = [s for rs in resources for scope in rs.scope_spans for s in scope.spans]
    (root,) = [
        s
        for s in spans
        if s.trace_id.hex() == r.headers["x-request-id"] and not s.parent_span_id
    ]
    (child,) = [s for s in spans if s.name == "analysis"]
    assert (
        root.name == "http.request"
        and child.parent_span_id == root.span_id
        and child.trace_id == root.trace_id
    )
    attrs = {a.key: a.value for a in root.attributes}
    assert attrs["stream.error_code"].int_value == 500
    assert attrs["http.response.status_code"].int_value == 200
    assert attrs["outcome"].string_value == "error"
    (other,) = [s for s in spans if s.trace_id.hex() == saved.headers["x-request-id"]]
    assert {a.key: a.value.string_value for a in other.attributes}[
        "http.route"
    ] == "/api/analysis/{analysis_id}"


@pytest.mark.asyncio
async def test_disconnect_stops_body_reader():
    async def disconnected():
        return {"type": "http.disconnect"}

    assert await http_limits.read_body(disconnected) is None


def test_hybrid_default_preserves_explicit_legacy_choice():
    url = "https://github.com/Org/Lib"
    assert main.Analyze(repo_url=url).arm == "hybrid"
    assert main.Analyze(repo_url=url, arm="lexical").arm == "lexical"


def test_otlp_requires_explicit_opt_in(monkeypatch):
    monkeypatch.delenv("GROUNDWORK_OTLP_PORT", raising=False)
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:4317")
    monkeypatch.setattr(
        telemetry,
        "BatchSpanProcessor",
        lambda *args, **kwargs: pytest.fail("Unexpected exporter"),
    )
    telemetry.build_provider().shutdown()
