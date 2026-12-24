# API operations

## Acceptance criteria

A local operator needs to distinguish process health, storage failure and individual failed requests. The baseline has liveness, per-process admission limits and local JSONL traces.

- Reject declared and streamed HTTP bodies over 16 KiB before parsing or starting analysis. Preserve SSE and disconnect handling.
- Give each request a server-generated correlation ID. Trace route templates, response status and streamed failures without recording request contents.
- Keep health independent of storage. Readiness checks SQLite access without changing user rows or calling external providers.
- Keep remote export off by default. Verify opt-in OTLP/gRPC with a loopback receiver, including span relationships and exclusion of sensitive fields.

## Local use

Run `make api` from the checkout with the project Python environment installed. The service listens on 127.0.0.1:8000. Leave `GROUNDWORK_PROVIDER` off for source review. The hybrid arm is the default for new requests. An explicit lexical, keyword or graph request retains its selected arm.

- `curl -i http://127.0.0.1:8000/api/health` checks process liveness and configured provider capability.
- `curl -i http://127.0.0.1:8000/api/ready` initializes the normal cache schema if needed and tries a rolled-back write transaction affecting zero rows. HTTP 503 means storage access failed. Check the database path, permissions and contention. This probe cannot guarantee space for a future snapshot, full schema integrity, GitHub connectivity or inference availability.
- `GROUNDWORK_TRACE="$PWD/.local/api.jsonl" make api` enables local rotating trace files. Search by the response's `X-Request-ID` in the trace field. With tracing disabled via SDK configuration, a standalone ID still accompanies the response.
- With a trusted local collector already listening, `GROUNDWORK_OTLP_PORT=4317 make api` enables the [OpenTelemetry Python gRPC exporter](https://opentelemetry.io/docs/languages/python/exporters/). Omit the port and restart to turn it off. Standard OTLP environment variables alone do not enable export. The endpoint is restricted to IPv4 loopback with no proxy or TLS. Only use it on a trusted host. A local collector may forward data according to its own configuration.

Request spans record the matched route template and HTTP status. Read the terminal event for SSE errors, which can occur after HTTP 200. The trace records these under `stream.error_code`. Traces may include commit IDs, model identifiers, benchmark case IDs, counters, timings and stage outcomes. Keep them private. The 512-span background queue uses batches of up to 64, a 500 ms schedule and a two-second exporter timeout. Delivery is best effort. A saturated queue, receiver outage or abrupt exit can lose spans.

The application accepts at most 16 KiB of request body data within ten seconds. It checks the declared and accumulated sizes before parsing. The existing per-process rate limit runs after parsing on budgeted routes. The application cannot prevent upstream buffering. Keep edge size limits, authenticated access, durable storage isolation, shared admission control and staging validation as public launch prerequisites.

## Verification

From `backend/` with the project environment activated, the focused run produced the following output.

```text
python -m pip check
No broken requirements found.
python -m ruff check main.py http_limits.py telemetry.py tests/test_operations.py
All checks passed!
python -B -m pytest tests/test_operations.py tests/test_workbench.py tests/test_api.py -q --tb=short
48 passed in 0.65s
```

The [operations tests](../../backend/tests/test_operations.py#L26-L206) include 24 concurrent ASGI requests, a held SQLite write lock and recovery, declared and chunked size boundaries, and a real local gRPC service decoding the exported protobuf. The stream failure is injected. No production collector, proxy, sustained load or historical issue execution was tested. The request handling lives in [http_limits.py](../../backend/http_limits.py#L17-L89), the probes in [main.py](../../backend/main.py#L104-L120) and the exporter in [telemetry.py](../../backend/telemetry.py#L71-L105).

## Release and recovery

Use Node 24, npm 11 and Python 3.11. Follow the [setup steps](../../README.md) and run `make check` before promotion. The Vercel configuration uses frontend as root, npm ci, npm run build:portfolio and only portfolio/out as publishable output. Check offline navigation, licenses, source URLs, the saved patch digest, browser errors, CSP headers and the mobile dashboard in a separately authorized preview. Promote the same immutable output. Roll back by restoring the previous verified static deployment or rebuilding its Git revision. No public deployment or external staging check was performed.

Keep the live API on loopback. A production service still needs authentication, ownership checks beyond opaque IDs, per-user admission limits, billing controls and privacy review. The SQLite schema migrates from version 0 to 1 under a write lock. Back up before upgrading. Stop the local API, copy the database with SQLite's backup command to a new private file and verify it with `PRAGMA integrity_check`. Test restoration by starting the matching revision against a separate restored copy via GROUNDWORK_DB. Older code assumes the original draft schema, so roll back code and database together. Never put a database, environment file, model weight or local scratch cache in the static export.

A 410 means the snapshot or alias expired or was evicted. Resolve the issue again. A 409 during drafting means the source or configuration needs refresh. For a 503 check /api/ready, write access and free space, then model enablement on /api/health. For slow reads inspect the request ID in local telemetry and compare against [the 320-request read smoke](load.md). Streaming failures may follow a successful HTTP status. Check the terminal event.
