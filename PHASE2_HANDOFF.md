# Groundwork Phase 2 handoff

## Objective and authority

Continue the existing branch `feature/issue-workbench-6e039ca` from Phase 1 commit `5f57787`. Preserve Git history, negative results and previously inspected benchmarks. The goal is useful, source-grounded Python issue repair with independently reproducible evidence, suitable for a developer trying a public project. Avoid unsupported behaviour claims and keep JS/TS source review.

The user permits reversible project changes, free trusted tools, models, dependencies and VM setup, local tests and commits. No paid requests, remote pushes, public deployment, outside communication, system-wide security changes or personal file deletion. Never execute downloaded repository code on the host. Keep hidden evaluator material separate from solver tools. Never call a clean application a solve. Do not build Verdikt here.

## Required checkpoints

1. Verify prior results, reconcile running work. Isolate untrusted code in disposable restricted VMs. Independently test pristine, accepted and generated patches with evaluator and preservation tests, deduplicate execution and bind verifiable evidence to each assignment. Keep timeouts, failures and unknowns explicit.
2. Diagnose sampling, ranking, function and line errors. Measure simpler and graph baselines, improved retrieval, coverage, precision, recall, MRR, memory and latency. Use prior data for development only. Freeze 30+ additional issues, task hashes, budgets and configuration before fresh comparisons.
3. Build a typed evidence-driven workflow with bounded tools, context, tokens, retries, abstention, repair, anchored multi-line edits, validation, inference boundaries and a stronger compatible local model. Measure model comparisons and preserve raw redacted trajectories, failure categories, uncertainty and costs.
4. Harden API input, budgets, concurrency, identity, operational telemetry, storage, recovery and deployment. Test OTLP interoperability, isolation, cleanup, load and failure paths. Provide a read-only static portfolio and benchmark UI. Preserve live mode. Test desktop, mobile, accessibility and offline behaviour from a clean checkout.
5. Review independently, retain real failures, prepare five-person study without outreach. Document architecture, measured results, diagrams, setup, tradeoffs, troubleshooting, deployment, rollback and exact changes. Write ENGINEERING_DEEP_DIVE.md with worked examples, source ranges and interview questions. Final assessment includes truthful resume bullets and unresolved decisions.

## Recovery checkpoint

No uncommitted implementation was present at recovery. Phase 1 baseline, commands, evidence and known packaging incident are in [PROGRESS](PROGRESS.md), [verification](docs/verification.md) and [benchmark](docs/benchmark/README.md). A clean clone at 5f57787 passed `make check` with 205 pytest and 36 Playwright cases in 1.54s and 14.8s respectively. Parsed the manifest and records and checked every saved patch digest. On 30 issues, keyword, lexical and graph hit 8, 18 and 19 top-three files. 25 targets sampled, 24/205 changed lines visible for graph. Twelve applicable assignments, nine patch digests, eight cases and three matching old lines. Runtime checks pending.

M5 ARM64, macOS 27.0.1, 16 GiB, about 320 GiB disk free. Project-local Node under `.local/bin`, Python 3.11 in `.venv`. Use `export PATH="$PWD/.local/bin:$PWD/.local/uvtools/bin:$PWD/.venv/bin:$PATH"` from this root. Commands include `make check`, `make demo`, `make api`, `make evaluate`. Use `python -IB` for scratch scripts. Never insert a source-data directory into Python's import path. Historical input cache in `.local/bench`, patches in `.local/bench/drafts`. Qwen 0.5B in `.local/llm/local.gguf`, 1.5B in `.local/llm/comparison/local.gguf`, llama.cpp b13638 in `.local/llm/llama-b13638`. The interrupted 7B download under `.local/llm/phase2` is sparse. Resume its chunks and verify the digest before use.

No Docker or Podman at recovery. Swift and Apple Virtualization.framework confirmed available by a locally signed project probe. Next build and probe a minimal ARM Linux guest with no network or filesystem shares. Validate hidden regression and preservation tests first on pytest case 6202, then all prior candidates. Retrieval, solver and frontend work proceed in separate files. See the most recent checkpoints below for current state.

## Second recovery at c152f98

Supersedes the earlier download note. Both models are complete and SHA-256 checked. Fresh six-repository manifest and seven retrieval arms already recorded. Never tune on this split. Raw hybrid hits 24/30 and sampling 28/30. Full backend suite passed 260 tests. Reconcile aggregate audit mismatch before relying on the reports. VM probes saved locally, historical execution remains pending. Portfolio, solver, VM and evaluation work recovered together before integration.

## Retrieval integration

From backend, python -B -m bench.phase2_audit checked 210 development and 210 held-out assignments offline. Canonical JSON comparison now handles integer percentile keys without changing measurements. Fresh hybrid top one 22/30, top three 24/30, sample 28/30, function hits 3/20 eligible issues and 3/52 functions, visible old lines 12/113. Hybrid uses enhanced sampling in pipeline and cache invalidation includes both edit modules. Existing 260 tests passed after pipeline wiring. Next validate default API and runtime evidence.

## Portfolio and client

Frontend lint, TS, production builds, 44 live and 10 portfolio browser tests passed. Static export checked 42 entries without API handlers. Real provider-off Click 3903 hybrid smoke 8371 ms desktop miss and 854 ms mobile cache hit. See frontend/evidence/phase2-recovery.txt. Preview on 3192, workbench 3001, keyless API 8000. Model browser responses mocked in automation.

## Bounded model and API comparison

On first five frozen cases, python -m bench.solve with equal hybrid budgets produced 2/5 applicable 7B patches, 0/5 for 1.5B. Median wall seconds 12.43 vs 3.27. No paid API. See docs/phase2/models for hashes, settings and repeat failures. Added request and stream limits, readiness and loopback OTLP. From backend, ruff check . passed and python -B -m pytest tests -q passed 272 in 2.25s including protobuf receiver. Runtime replay in progress.

## Storage and local read concurrency

PRAGMA user_version 1 adds bounded aliases so reuse retains scope without copying payloads or renewing TTL. Incomplete downloads bypass reuse. Focused cache, workbench and operations suites passed 44. python -B -m bench.load recorded 320/320 correct synthetic snapshot reads. Eight-client p95 was 7.16 ms. This excludes GitHub and inference. See docs/phase2/load.md.

## Isolated test results

Apple Virtualization.framework, disposable 1 GiB ARM64 guests. python -B -m runner.prepare --offline verified 39 inputs. runner.replay used original evaluator groups, separate reference and generated stages. docs/phase2/runtime-original.json covers nine historical patches. runtime-reviewed.json preserves the initial pytest version correction and first two fresh candidates. runtime-pytest.json restores the pytester plugin explicitly required by tox.ini. The later file supersedes only those case environments. Historical pytest #6189 cc582843 passed 73/73 vs original 72/73. Fresh xarray #4627 58ca2c11 passed 33/33 vs 32/33. No other positive in these files. These are local check results, not maintainer validation. Receipt support added after initial runs. From backend, ruff check runner tests/test_runner.py passed. python -B -m pytest tests/test_runner.py -q reported 18 passing. Additional 25 paired cases running in docs/phase2/continuation. Never retune on exposed tasks. Keep the first 5 and remaining 25 disjoint.

## Reproducibility and verified replay

Clean clone 899c93e with existing Python environment and isolated database passed pip check, Ruff and 295 backend tests in 2.95s. Both readiness probes HTTP 200. Frontend now leads the static demo with licensed xarray #4627 and distinguishes the later pytest follow-up from its original recording. Static 12/12 including actual digest downloads, lint, TS and portfolio production build passed. First five comparison remains separate pending continuation.

## Final recovery and paired report

HEAD ade9899 with unfinished replay and documentation preserved. The recorded first 5 and remaining 25 tasks match frozen configuration hashes and input pins for both Qwen models. No inference repeated. From the root, python -IB docs/phase2/continuation/report.py reconciled 60 records and 99 calls. The matching recheck.py reapplied all 14 remaining patches. First-to-final applicable counts were 2 to 3 on 1.5B and 13 to 13 on 7B. No explicit abstentions. Median seconds 3.742 and 12.416. VM runs in progress, with one malformed evaluator ID on pytest-7521. Reject that assignment without excluding other cases. Preserve batches 3f2f946dd6a14dffa4baa4390a6eecf5 and 9898a86337274992b7b7fda04c4c5b00 in .local/vz and .local/last.trace. Next reconcile independent results, improve live validation and localisation without modifying frozen comparators, refresh portfolio and verify a clean release.

## Runtime adjudication and traces

From backend, python -B -m bench.outcomes --offline-dataset verified six signed continuation results. The original five include one earlier unsigned VM pass. Across 30 tasks per model, 7B had 2 verified, 4 regression failures and 7 unknowns among 13 applicable drafts. 1.5B had no passes, 1 regression failure and 2 unknowns among 3 applicable. SymPy #12092 passed all 44 selected checks after the change. pytest-7521 contains a malformed preservation ID. Rejected before boot and preserved in the denominator. Added per-case rejection so the batch can proceed. The two replay batches used runner sources committed at d7c82b7 while the checkout HEAD was ade9899. The 25 runner and trajectory tests passed. No inference repeated. See docs/phase2/trajectories.md and continuation/outcomes.json.

## Live reliability and portfolio integration

Both archived 210-row retrieval audits reconcile, ignoring JSON key order. Matching full pre-fix hunk text corrected stale coordinates and gave 3/49 function midpoints and 8/113 visible old lines alongside frozen 3/52 and 12/113. Development-only refinement moves definition-only windows past docstrings, with 44/205 vs 43/205 lines and no function gain. Live draft review withholds obvious duplicate operations and suppresses unsupported test claims. Both changes invalidate cached analyses. They are outside the frozen comparison. Focused live workbench tests passed 28. Frontend built both variants, 44 browser tests and 14 offline tests passed. CI and make check now include the portfolio. Next verify clean install and production builds and reconcile final documentation.
