# Groundwork work log

Base `6e039ca1a8dd403d3babb071a49da400184fa1d1` on main. Local branch
`feature/issue-workbench-6e039ca`. Kit kept outside Git. No push, deployment,
paid inference, historical test execution or contact with maintainers.
See the packaging incident and its mitigation below.

## Acceptance criteria set before implementation

A developer new to a Python project can locate the likely edit, inspect the
source and tell exactly which checks ran. Compare top-three localisation
against keyword search on the same pre-fix files. Keep lexical ranking as the
default until graph ranking justifies the extra complexity. Evaluate repairs
separately from retrieval. Require independent execution evidence for a solve.

1. Baseline captured, supplied patch checked and integrated. Strict CI, no tracked bytecode.
2. Public-only commit-pinned acquisition, bounded storage, immutable follow-ups including restart, concurrency, refresh, stale and offline tests.
3. Inspectable Python and JS/TS windows, narrow observation checks, negative tests for false claims, exact excerpts and scope.
4. Opt-in asynchronous structured edits, isolated apply check, failed attempt retained, no execution without trusted isolation. Metadata-only nested traces.
5. Offline one-click example and live path, truthful statuses, desktop/mobile browser tests, keyboard access, production build and visual review.
6. Historical selection rule, fixed comparison, raw evidence and uncertainty. Report missing execution and human review separately. Rehearse from a clean checkout and review diff before release.

## Initial inspection

- Git clone matched reviewed SHA. Reviewed kit, frontend instructions, project inventory, CI, sources, dependency manifests and original tests. No local product changes.
- Original GitHub lookups and follow-ups use mutable URL state. Model keys rotate between providers. A definition can mark behaviour verified. Build ignores TS errors. Patch test applies a hardcoded example. Old README claims exceed evidence.
- `git apply --check` succeeded. Baseline installs underway. System has Python 3.9, bundled Node 24 but no npm on PATH. Bootstrapping uv and npm under ignored .local. No Docker, Podman or local model runtime found.
- Next steps are to record baseline, test starter patch, then implement and verify each slice above.

## First checkpoints

- `git apply --check`, `git apply`, `git diff --check`, then `python -B -m unittest discover -s tests -p test_analysis_contract.py` passed (13 tests). Starter commit 05b6c9d. Git had no author configured, so local commits use Codex <codex@localhost>.
- Kept unmodified and patch-only exports under ignored .local to run original suites during installs. Original npm ci succeeded. Lint reported 97 errors and 48 warnings. TypeScript passed. Bundled Node could not load Next SWC on macOS.
- `python -B -m pytest -q tests/test_{cartographer,retrieval,evidence,analysis_contract}.py` passed 48 tests on Python 3.12. Pinned Click issue 3903 fetched at 2247b35ea1c47c727d7a06e51fa280e12a863ff6 with 84 source files, two oversized. No repository code executed.
- Pilot five cases and 30 separate cases processed offline after public data acquisition. On 30, keyword hit 8, lexical 18 and graph 19. Graph won two and lost one against lexical. Keep lexical by default. Model and sandbox work tracked separately.
- Pending API integration tests, review of historical evidence, UI validation, fresh checkout and final documentation.

## Resumed review and fixes

- Rechecked the kit and Git. The 11 starter files match all patch hunks. Only two Git blob metadata lines differed. Archived Python 3.11.18 runs were 28/28 original in 86.79 seconds and 41/41 patch-only in 10.70 seconds. No speed comparison, both depended on GitHub. The original production build passed with its existing typecheck bypass on official Node 24.
- Independent critic reproduced an unseen-window edit and a comment-only replacement passing Git. Limited edits to the three supplied windows, rejected placeholders, tested both failures. Labelled Markdown as pre-draft. The critic also replayed all 90 retrieval assignments with zero mismatches.
- 88a2ae8 recorded the first model pilot. No patch in 15 assignments. 2240c2f selected exact numbered lines, but the model copied an unrelated prompt example into a syntactically valid patch. Removed it and added identifier and compile checks in 7c980b2. Qwen2.5-Coder-0.5B Q4_K_M and llama.cpp b13638 were downloaded and checksum verified locally.
- The locked model run at 7c980b2 completed all 90 assignments. 13 produced candidate patches, 77 had none. Unexecuted patches remain pending. Added a separate post-run guard after observing bare expressions. Preserve the locked result separately from the next replay.
- Current `python -B -m pytest tests -q --tb=short` passed 179 on Python 3.11.18. `ruff check .` passed from backend. No-key, public-static analysis uses no paid provider or token rotation.
- Frontend lint, typecheck, production build and Playwright passed. 30 desktop/mobile cases in 12.2s. Next are independent Git replay, post-review evaluation, live browser path, release instructions, exact line map, clean install and rollback check.

## Independent replay and review

- f079cd6, 446da34 and 06cc277 integrated the API, frontend and historical comparisons. The independent critic checked 90 assignments in each model run against Git and the source. In the second run 9 applied. Three edits only changed docstrings, two introduced recursion and two dropped a return. The remaining two dropped assignments. Application is a weak quality signal.
- fcec08e rejects those patterns and cancels model work on client disconnect or deadline. From backend, `ruff check .` passed and `python -B -m pytest -q tests --tb=short` passed 186 in 1.44s. A fresh diagnostic run on these already seen issues is under way. Keep it separate from the locked metrics.
- A clean local clone at 06cc277 passed both dependency installs, pip check, Ruff, 180 backend tests, 13 contract tests, lint, types, build and 30 Playwright cases. The real Click #3903 smoke used loopback services. Cold desktop analysis took 7869ms, cached mobile 825ms. Raw browser evidence in frontend/evidence.
- Remaining work includes local entry points, clean verification of current HEAD, final evidence and rollback notes. No permitted isolation for historical code or independent human judgements available. Neither is counted as success.

## Final release review

- Re-read the full kit, verified the starter patch diff again and compared fcec08e to all new run configuration hashes. 115 focused tests passed. The retrieval replay matched all 105 assignments by SHA, source sample, arm and top three. Identical quote audit. The tighter edit checks left 0 of 90 usable drafts for the 0.5B model.
- Acceptance for the final fixes is to keep missing token counts distinct from provider failures, reject new ellipsis placeholders and extra same-line statements, require a pinned SHA on every live excerpt and reject a refresh with a different issue. Run synthetic regressions and use the same task budgets for a larger local model on previously exposed cases. Keep the original runs unchanged.
- Local make demo and make api booted successfully. A fresh provider-off Click browser test returned pinned source, lookup and reload at both widths. Corrected the project-local uv environment by seeding pip. No machine-wide install.

## Verified release candidate

- 3c7be2c fixed SQLite expiry during draft storage (a reproduced foreign-key error), placeholder edits and missing usage handling. The verifier checked all nine prior drafts against fcec08e, reproduced the disconnect cancellation, and joined the full 0.5B evaluation. Independent feedback prompted the race and provider fixes.
- b378839 binds the web client to the actual repository, issue, requested revision and retrieval arm on refresh. A stale response fixture omitted the requested pin and failed at both widths. Corrected it to match the API while retaining the negative cases. All 194 pytest and 34 Playwright cases passed locally. Clean checkout also passed Ruff, pip check, 13 contract tests, lint, tsc and build. The keyless live smoke with the new API returned 2849 ms cold and 841 ms warm.
- Additional Qwen 1.5B diagnostic at b378839 uses the same exposed cases. The pilot surfaced an edit that removed imports and an out-of-scope reference to a nested function argument. Require preservation of imports and reject newly unbound global reads across scopes, without rejecting a valid closure. Keep the measured model configuration frozen during the run, add negative and positive tests, then replay separately.

## Independent check of the larger model

- At b378839, 16 drafts applied over 90 assignments. Eight edits were on an accepted path. A second verifier independently checked the two pilot and 16 later artifacts, corroborated the two blocked pilot edits and found a failure in pytest case 7236. Two drafts discarded a standalone call and installed a no-op teardown. 2531ddd added scope checks, import preservation and independent old-line overlap. Clean checks passed 199 backend and 34 browser tests. The detached rollback rehearsal matched the base.
- Final acceptance for the additional safety review is to reject a lost standalone call, retain a valid changed call, reject new direct dynamic execution primitives, and keep every previous run separate. These checks cannot establish behaviour. Preserve the failures, verify the changed solver against the complete set and document the limit.

## Release verification and live model result

- dfa4755 passed 205 backend tests in 1.66s and 34 browser tests in 18.4s in the independent clone. The verifier reproduced rejection of all four previously saved pytest-7236 artifacts. Results include 12 applying drafts across 90 assignments, 3 on accepted old lines, zero runtime-confirmed solves. The guard run returned exit 2 as expected for pending runner results. The original audit reproduced exactly.
- While packaging, Python started importing an ignored pinned Click types.py in place of stdlib types. It failed at the typing import on line 9. No Click function or historical test ran. Verified the three saved file digests and moved them and cached bytecode to data filenames outside the import path. Packaging now uses isolated Python with bytecode disabled. See docs/verification.md.
- The live pytest 6189 model API test on dfa4755 selected python.py first, returned the same diff digest as the graph benchmark, and downloaded identical bytes. The original license is MIT. Add an offline replay with pinned excerpts, real model result and checks, issue paraphrase and license. Acceptance is an unchanged downloadable digest, no external traffic, evidence navigation, warning and explicit unavailable runtime checks on both widths. Keep the separate synthetic Click example and all its tests.

## Final handoff

- `c8016c6` adds a real pytest draft replay. The original live download, benchmark graph result and offline download share a SHA-256 digest. Independent review confirmed the pinned excerpts and MIT notice. The live path used 2,206 model tokens. The hand-authored Click example remains labelled separately.
- Clean clone, Python 3.11.18 and Node 24.24.0. `make check` passed pip check, Ruff, 205 pytest cases in 1.51s, ESLint with zero warnings, TypeScript, Next production build and 36 Playwright cases in 13.7s. The 13 contract tests passed separately. Offline replay took 146 ms desktop and 137 ms mobile. [Full output](docs/local-checks.txt).
- `make evaluate` passed. The final `make evaluate-model` returned 2 with all 105 assigned rows retained and 12 unverified drafts across the 90 non-pilot assignments. The quote audit matched byte for byte. No independent resolutions. [Results](docs/benchmark/README.md).
- [Exact changed paths and inclusive line ranges](docs/changed-lines.txt) · [Run, release and rollback checks](docs/verification.md). The local model server was stopped. The preview is keyless. Main and production are unchanged.
- Next evidence requires separately approved, digest-pinned isolated environments and signed operator results. Verify the reference before and after, then adjudicate the 12 pending candidates using the evidence contract. Run a new locked comparison on fresh issues before making new generalization claims. The five-developer study requires independent consent and participation. No outreach or deployment was performed.

## Phase 2 recovery

- Read the brief, kit, repository and reports. The pre-interruption clean check at 5f57787 passed 205 pytest cases and 36 browser cases. Independently reconciled 90 historical assignments, 12 applying, 9 unique patches, 8 issues and 3 old-line hits. The 7B download was incomplete and the existing public issue references were preserved.
- [Phase 2 handoff](PHASE2_HANDOFF.md) records the objectives, constraints, commands and acceptance gates. Apple Virtualization.framework probe returned true. Next test a pinned ARM guest, then the reference and proposed changes. Keep the fresh comparison separate from the historical cases.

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

## Phase 2 release check

Code checkpoint e592d40. A clean local Git clone, isolated DB, newly installed backend environment and npm ci passed make check. Python 317 in 3.77s, 44 workbench browser tests in 17.1s and 14 static in 8.2s. Both builds, Ruff, pip check, ESLint, TypeScript and evidence checks passed. Git status remained clean. Both model hashes matched. The offline reports and dataset adjudication regenerated without diffs. Real public Click issue 3903 keyless smoke passed at desktop 8373 ms and mobile 323 ms. Desktop and mobile result layouts inspected. No model server running. No paid requests, external deployment, push or outreach.

Final evidence and limitations are in docs/phase2/release.md, docs/phase2/runtime.md, docs/phase2/continuation/README.md and ENGINEERING_DEEP_DIVE.md. No pending inference. Nine paired runtime decisions remain unknown under strict policy. Function selection and retries remain weak. Keep the live API private. Any future generalization test needs a newly frozen untouched cohort. Public release and developer outreach require separate approval.
