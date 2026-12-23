"""OTel spans with rotating JSONL and optional loopback OTLP export. No automatic exception recording."""

import json
import logging
import os
import re
import subprocess
from contextlib import contextmanager
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler
from pathlib import Path
from uuid import uuid4

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import StatusCode, get_current_span


class LocalExporter(SpanExporter):
    def __init__(self, path: str):
        self.handler = RotatingFileHandler(
            path, maxBytes=4 * 1024**2, backupCount=2, encoding="utf8"
        )

    def export(self, spans):
        for span in spans:
            row = dict(
                stage=span.name,
                trace=f"{span.context.trace_id:032x}",
                span=f"{span.context.span_id:016x}",
                parent=f"{span.parent.span_id:016x}" if span.parent else None,
                ms=round((span.end_time - span.start_time) / 1e6, 3),
                **dict(span.attributes),
            )
            self.handler.handle(
                logging.LogRecord(
                    "groundwork", logging.INFO, "", 0, json.dumps(row), (), None
                )
            )
        return SpanExportResult.SUCCESS

    def shutdown(self):
        self.handler.close()


def revision() -> str:
    try:
        value = (
            os.getenv("GROUNDWORK_AGENT_SHA")
            or subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=Path(__file__).parent,
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=1,
            ).strip()
        )
        if re.fullmatch("[0-9a-f]{40}", value):
            return value
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def build_provider() -> TracerProvider:
    # Supply only the service name. Default resource detectors can leak host metadata.
    tp = TracerProvider(resource=Resource({"service.name": "groundwork"}))
    if port := os.getenv("GROUNDWORK_OTLP_PORT"):
        if not re.fullmatch("[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
            raise ValueError("GROUNDWORK_OTLP_PORT must be a port from 1 to 65535")
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
            OTLPSpanExporter,
        )

        exporter = OTLPSpanExporter(
            endpoint=f"127.0.0.1:{int(port)}",
            insecure=True,
            headers={"x-service": "groundwork"},
            channel_options=(("grpc.enable_http_proxy", 0),),
            timeout=2,
        )
        tp.add_span_processor(
            BatchSpanProcessor(
                exporter,
                max_queue_size=512,
                max_export_batch_size=64,
                schedule_delay_millis=500,
            )
        )
    if path := os.getenv("GROUNDWORK_TRACE"):
        tp.add_span_processor(SimpleSpanProcessor(LocalExporter(path)))
    return tp


def stream_error(code: int) -> None:
    span = get_current_span()
    span.set_attributes({"outcome": "error", "stream.error_code": code})
    span.set_status(StatusCode.ERROR)


_provider = build_provider()
_tracer = _provider.get_tracer("groundwork")
_agent = revision()
_scope = ContextVar("scope", default=None)


@contextmanager
def stage(
    name: str, *dependencies: str, target: str | None = None, task: str | None = None
):
    scoped = _scope.get() or {
        "run_id": uuid4().hex,
        "agent_sha": _agent,
        "task_id": task or uuid4().hex,
    }
    if target:
        scoped = dict(scoped, target_sha=target)
    token = _scope.set(scoped)
    try:
        with _tracer.start_as_current_span(
            name, record_exception=False, set_status_on_exception=False
        ) as span:
            span.set_attributes(
                dict(scoped, dependencies=list(dependencies), retries=0, outcome="ok")
            )
            try:
                yield span
            except BaseException:
                span.set_attribute("outcome", "error")
                span.set_status(StatusCode.ERROR)
                raise
    finally:
        _scope.reset(token)
