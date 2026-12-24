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

## Current state after final recovery

Application and QA checkpoint e592d40 on feature/issue-workbench-6e039ca. Earlier recovery notes and failed experiments are preserved in PROGRESS.md and Git. The Phase 2 implementation is complete for local use. The static demo opens on xarray #4627. See [release review](docs/phase2/release.md), [interview guide](ENGINEERING_DEEP_DIVE.md) and [line index](docs/phase2/changed-lines.txt). A clean install passed 317 backend, 44 workbench and 14 offline browser tests. Production builds and live pinned Click smoke passed. The browser suites use controlled API responses. No public deployment or human study took place.

On the 16 GiB Apple M5, the project-local Node and Python tools are under .local/bin, .local/uvtools/bin and .venv. From the project root run `export PATH="$PWD/.local/bin:$PWD/.local/uvtools/bin:$PWD/.venv/bin:$PATH"`. Run `make demo`, `make api` and `cd frontend && npm run build:portfolio && npm run preview:portfolio` in separate terminals. Local ports are 3001, 8000 and 3192. The last keyless service used GROUNDWORK_DB=$PWD/.local/release-final.sqlite. Use make check with 3191 and 3193 free. Detailed model startup is in README. Both model downloads are complete and SHA-256 checked. Files are .local/llm/comparison/local.gguf and .local/llm/phase2/qwen2.5-coder-7b-instruct-q4_k_m.gguf with llama.cpp b13638 under .local/llm. No model server is needed by the portfolio.

## Evidence to preserve

- No pending generation. Preserve both batches. Commits d7c82b7 and 2eec94b reconcile the original 5 plus remaining 25. The original solver and retrieval sources are hash-pinned. No fresh blind claim. Two independently checked repairs on 7B, zero on 1.5B. The historical pytest #6189 result is separate. See [model results](docs/phase2/continuation/README.md) and [runtime details](docs/phase2/runtime.md).
- The continuation's two guest batches are under .local/vz/3f2f946dd6a14dffa4baa4390a6eecf5 and .local/vz/9898a86337274992b7b7fda04c4c5b00. Guest traces record HEAD ade9899 with the measured runner changes committed at d7c82b7. The malformed pytest-7521 ID interrupted batch one. The updated runner retains invalid cases and continues. The combined report includes both batches and the rejection. Six continuation decisions have signatures. Never treat skipped tests or failed controls as passes.
- Static data and private diff cache in .local/bench. From backend run `python -B -m bench.phase2_audit` for the 420 assignments and `python -B -m bench.outcomes --offline-dataset` for signed evidence. Keep the 24/30 top-three, 28/30 sampling, 3/52 function and 12/113 lines frozen. Corrected coordinates yield 3/49 and 8/113. Live source refinement was assessed only on development. [Read the diagnosis](docs/phase2/localization.md).
- Real OTLP receiver interoperability and redacted trajectories are documented in [trajectories](docs/phase2/trajectories.md). Verdicts are separate from generation. No Verdikt service is included.

## Outstanding limits

Nine paired drafts remain unknown from incomplete tests, malformed labels, environment failures or failed controls. Original groups must stay intact. Do not relaunch the model on these records to fill gaps. Further generalization research requires new unseen tasks. No deadline or monitoring remains. Wait for explicit authorization before deployment, contacting participants or paid use. The live API requires identity, quotas, privacy review and staging before any public release.
