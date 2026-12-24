# Groundwork trajectories for Verdikt

A reviewer can reconstruct the continuation's 50 solver runs, distinguish a recovered edit from a solved issue and match the independent verdicts to the exact candidate patches. The baseline is the existing [OpenTelemetry SDK instrumentation](../../backend/telemetry.py#L71-L139). No Verdikt service or collector is needed to audit these files.

## Acceptance checks

- Each saved generation tree must agree with the corresponding assignment, revision, token total and terminal status. Each child has a path to one root.
- An explicit abstention and a retrieval exception must produce distinct outcomes without leaking fixture issue text, source, provider output or exception strings. A real loopback OTLP receiver must preserve parentage and exclude sensitive request fields.
- Each independent verdict must match its patch digest and the VM report. Count missing executions separately. A draft that passed Git application remains pending until evaluated.

From the project root after backend setup, these commands use versioned evidence and local fixtures. They need no private benchmark cache, model weights, credentials or target execution.

```sh
set -o pipefail
.venv/bin/python -IB docs/phase2/continuation/report.py | diff -u docs/phase2/continuation/results.json -
(cd backend && ../.venv/bin/python -B -m pytest -q tests/test_trajectories.py tests/test_operations.py::test_otlp_receiver_stream_error_and_privacy)
```

## What the evidence shows

| Observation | Evidence | Interpretation |
| --- | --- | --- |
| Generation | [1.5B](continuation/data/1.5b.trace.jsonl) and [7B](continuation/data/7b.trace.jsonl) | 256 and 246 spans across 25 tasks each. 14 pending applications and 36 runs without a patch. These counts exclude the earlier five pairs. |
| Tool error and recovery | 1.5B on `sphinx-doc__sphinx-8269` | `tool.edit` failed, a corrective call succeeded and `checks.apply` reported `applied`. The independent preflight subsequently failed. The repair remains unresolved. |
| Failed verification | [VM traces](continuation/runtime.trace.jsonl), `sphinx-doc__sphinx-8459` | The candidate failed regression checks after successful preflight. |
| Confirmed resolution | [VM report](runtime-continuation.json), `sympy__sympy-12096` | One failing regression and 43 passing preservation checks before the edit. Both the accepted fix and the generated candidate passed all 44 checks. |
| Interrupted execution | `pytest-dev__pytest-7521` | Invalid test IDs stopped the guest before boot. The error span lacks test counters and there is no independent verdict span. The report records this as unavailable. |
| Abstention and retrieval failure | [Controlled tests](../../backend/tests/test_trajectories.py#L21-L63) | Mocked provider reply and injected ranker exception exercise the actual solver orchestration and JSONL exporter. The first yields `patching=abstained` and `solve=no_patch`. The second yields `retrieval=error` and `solve=infra_error`. Neither is a measured model result. |

The 49 runtime spans comprise 35 completed guest calls, one pre-boot error and 13 independent verdicts. The verdicts include one verified patch, five regression failures, one failed preflight and six unavailable evaluations. Guest completion describes a call returning a result, which may include incomplete tests.

## Reconstructing a trajectory

Group solver spans by `trace`, connect `parent` to `span` and retain the task, revision, run and implementation identifiers. The JSONL exporter writes spans when they finish. Children generally precede parents. The `dependencies` list names logical prerequisites. Summing inclusive durations double counts nested stages. Use the root's `ms` for run duration. A successful retrieval call says nothing about whether the selected source was useful.

The [solver](../../backend/bench/solve.py#L204-L266) and [independent runner](../../backend/runner/replay.py#L174-L215) run separately. Match the model-specific generation file and task to [rechecked drafts](continuation/rechecked.json), then match task, target revision and patch SHA-256 to `checks.independent`. Use the report for before, accepted and candidate vectors. Guest spans alone do not identify a patch or its role. The runtime export covers two batches at HEAD `ade9899` with local runner changes. The commit field alone cannot reproduce that working tree. Consult the recorded runner and input digests. Trace files are observations, not signed proof of correctness.

## Capture a new local export

From the checkout root, start the API with a fresh destination. Use a second terminal for the health request, then stop the API normally.

```sh
mkdir -p .local
GROUNDWORK_TRACE="$(mktemp "$PWD/.local/trajectory.XXXXXX")" make api
```

```sh
curl -i http://127.0.0.1:8000/api/health
```

Match the response's request ID to the JSONL trace ID. To send OTLP/gRPC to a trusted loopback collector, run `GROUNDWORK_OTLP_PORT=4317 make api`. See [operations](operations.md) for delivery limits and [continuation reproduction](continuation/README.md) for the original inference protocol. The JSONL format is a metadata projection of SDK spans. It omits absolute timestamps and raw OTLP envelopes. Rotation at 4 MiB with two backups can split a trace.

Redaction relies on instrumentation selecting metadata and disabling automatic exception recording. The exporter serializes supplied attributes, so adding arbitrary text to a span can leak it. Treat task IDs, revisions and model identifiers as potentially identifying. Review new attribute names and values before sharing. Never use trace delivery as a substitute for the independent report.
