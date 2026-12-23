# Local HTTP concurrency check

## Acceptance criteria

A developer refreshing saved reviews needs to see the correct analysis even with several clients active. Compare a single client with eight concurrent clients. Use a fresh temporary database, an ephemeral loopback port and a separate API process. Send no GitHub or inference requests. Report p50 and p95 latency, status counts, transport errors and any identity or correlation failures. Require zero failed requests for this smoke check.

## Result

**320 of 320 reads returned HTTP 200** with matching analysis IDs and commit SHAs. There were zero transport errors, invalid responses, unexpected HTTP statuses, or missing or duplicate request IDs within either run.

| Concurrent clients | Requests | p50 ms | p95 ms | Failures |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 160 | 0.595 | 0.710 | 0 |
| 8 | 160 | 2.460 | 7.160 | 0 |

Run from the project root on macOS or Linux with the project virtual environment installed.

```text
cd backend
../.venv/bin/python -m ruff check bench/load.py
All checks passed!
../.venv/bin/python -B -m bench.load
[{"clients": 1, "statuses": {"200": 160}, "failures": {}, "p50_ms": 0.595, "p95_ms": 0.71}, {"clients": 8, "statuses": {"200": 160}, "failures": {}, "p50_ms": 2.46, "p95_ms": 7.16}]
```

[The script](../../backend/bench/load.py#L19-L142) writes eight synthetic minimal snapshots into a temporary SQLite database. It passes a reserved loopback socket to a separate Uvicorn process with a concurrency limit of 20, inference disabled and no inherited collector configuration. One successful readiness request precedes both measured runs. An HTTPX pool sends 160 sequential reads, then eight concurrent workers send 20 reads each. Each worker waits for its response before sending the next GET. The client measures elapsed milliseconds through receipt of the full response before JSON validation. Percentiles use nearest rank over received responses. A failed check exits nonzero.

This is a short warm local test on the development Mac. Small synthetic rows omit source data and most review fields. These numbers do not characterize production-sized payloads, concurrent writes, sustained throughput, admission limits, GitHub, model calls or a public deployment.
