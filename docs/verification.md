# Local release review — historical Phase 1 record

The results below are preserved at their original revisions. See the [Phase 2 results and current limits](phase2/release.md) for the subsequent independent checks and the separate 30-pair comparison.

**Ready for a local review of public code. Hold public deployment and claims of autonomous repair.** Groundwork now provides repeatable source evidence, a constrained experimental draft tool and a measured comparison. Its strongest demonstrated result is file localization. The evaluation does not establish a single independently verified repair or a developer productivity improvement.

Use [the complete changed-line index](changed-lines.txt) for inclusive original and new ranges. It covers deletions, tests, lockfiles, evidence and binary changes. The [work log](../PROGRESS.md) records the sequence and blockers.

## What changed and why

| Local commit or area | Decision | Reason and evidence |
| --- | --- | --- |
| Base `6e039ca` and kit `05b6c9d` | Applied all 11 starter files before the new work. Kept the small contract tests and legacy paired summary. | The old backend could select any cached revision, treat a name as proof and compute precision without independent prediction labels. The starter diff matches the kit hunks. Two Git blob metadata lines differ. |
| `c917d49` | Map Python definitions and calls with AST, JS/TS with Tree-sitter. Use bounded, line-numbered windows and check citations against the original bytes. | Exact qualification, aliases, ambiguity, stale content and unparsed files need explicit handling. A matching excerpt cannot establish runtime behaviour. |
| `88a2ae8`, `2240c2f`, `7c980b2` | Fetch public GitHub bytes at one verified commit. Ask a model to select a supplied line and return a replacement. Check anchors, syntax, scope and resulting bytes independently. | The first model could not reliably copy context. A prompt example leaked into two edits in a later pilot. Removing the example and validating locally improved rejection of unrelated output. |
| `f079cd6` | Replace URL-keyed follow-ups with immutable SQLite analyses, scoped drafts, server-sent progress, deadlines, admission limits and OpenTelemetry. | A moving branch, concurrent requests and restart must preserve the selected source. Runtime evidence must come from an independent operator. |
| `446da34` | Issue-first web client, schema-checked responses, keyboard controls, mobile tabs and a one-click recorded example. | The former experience required unrelated choices and credentials. The example now works with the API stopped and shows a failed check next to a passed check. |
| `06cc277` | Freeze a five-issue pilot and 30 different GitHub issues. Save all three arms, a manifest, traces, raw records, artifact validators and reviewer protocol. | The earlier heuristic coverage metric could not establish repair or prediction precision. The graph comparison is inconclusive. Lexical retrieval remains the default. |
| `fcec08e`, `3c7be2c` | Cancel on disconnect, cap draft lifetime and reject docstring-only changes, lost control flow, new cycles, placeholders and extra inline statements. Atomically store drafts only for live parents. | Independent inspection exposed nine flawed applying edits and reproduced a foreign-key race. The fixes preserve the original results. Missing token data is distinct from provider failure. |
| `b378839` | Enforce the live source revision, repo, retrieval method and issue on the client, including refresh and restore. | Server correctness alone would leave stale responses displayable. Added negative browser tests at two widths. |
| `2531ddd`, `dfa4755` | Use Python symbol tables, preserve imports, guard dropped standalone calls and direct dynamic execution references. Measure exact pre-fix line overlap independently. | The larger model used an inner function parameter from an outer scope, removed imports and replaced a call with a no-op. The verifier reproduced the failures and checked the subsequent rejections. These remain partial static checks. |

### Removed or replaced

* Retired rotating API keys, browser credential collection, synthetic cost estimates and provider fallback. Public acquisition and lexical lookup require no key. A single optional provider is configured on the server.
* Removed URL-only Q&A, mutable blame and lazy branch reads, the old MCP entry point, drift jobs and arbitrary offline fallback. Saved IDs and explicit source lookup replace them. The new database uses a separate file. Old cache entries cannot silently reappear.
* Removed PR submission, fork and contribution wizards. The user can review and download a labelled untested patch. The product has no GitHub write path.
* Removed generated onboarding, reading levels, free-form repository narratives, automated security and pattern summaries, decorative graphs, repeated cache indicators and terminal activity. They were disconnected from reproducible issue evidence. Static links, ranked excerpts, a check panel and a pre-draft report take their place.
* Removed LangChain, vector storage, redundant model roles, the old evaluation CLI, stale demo responses, tracked bytecode and unused visual assets. The original ground-truth files remain historical inputs. The new tests exercise the actual API and generated patches. The new [CI workflow](../.github/workflows/ci.yml) installs pinned dependencies, keeps type checks enabled and uses no live secrets.

## Recorded model example

Commit `c8016c6` adds a second offline path. A FastAPI TestClient smoke used the real GitHub and local model clients at `dfa4755`. We posted the [pinned request](live-model.json) to `/api/analyze`, passed its returned ID to `/api/draft`, then downloaded the result using both IDs. Analysis took 21,720 ms and drafting 902 ms. The patch matched the 30-case graph artifact for the same task byte for byte. The live request used 2,206 tokens. The historical run used 2,208. The live issue and the dataset statement can differ. This is one selected illustration, excluded from aggregate counts.

[Live trace](live-model-trace.jsonl) · [Replay data](../frontend/src/recording.json) · [Retained MIT license](../frontend/public/pytest-license.txt) · [Desktop](../frontend/evidence/desktop-replay.png) · [Mobile](../frontend/evidence/mobile-replay.png)

The verifier independently matched all three excerpts and the license to the archive. The displayed issue and explanation are authored paraphrases. Browser tests block external requests and check the downloaded digest, GitHub permalink, explicit execution gaps, reload, contrast and layout. The original Click walkthrough remains separate.

## Commands and observed results

The base and patch-only runs used separate exports. The backend runs involved GitHub, so their times cannot be used to claim an improvement. Clean verification used a local clone with no hard links, its own seeded Python 3.11.18 venv and an independent npm install. The dependency files did not change after installation. The clone was fast-forwarded from the local project for the final check at `c8016c6`. Hosted CI was not run.

| Location and command | Observed output or check |
| --- | --- |
| Original backend, `python -B -m pytest tests/` | `28 passed in 86.79s` |
| Original frontend, `npm ci`, `npm run lint`, `npx tsc --noEmit`, `npm run build` | Installed. Lint reported 97 errors, 48 warnings. Types passed. Production build passed on official Node 24 with the original type validation bypass. |
| Root, `git apply --check /absolute/path/to/Groundwork-Kit/initial.patch`, `git apply` with that file, `git diff --check` | Exit 0. Patch-only backend suite reported `41 passed in 10.70s`. |
| Clean root, `python -m pip install -r backend/requirements.txt -r backend/bench/requirements.txt`, frontend `npm ci` | Installed from pinned manifests. npm warned about the ESLint 9 support lifecycle. |
| Clean backend, `python -B -m unittest discover -s tests -p test_analysis_contract.py` | `Ran 13 tests`, `OK`. These cases are included in pytest. |
| Clean root, `make check` | Exit 0. [Actual command output](local-checks.txt) includes both stacks. |
| Backend, `python -m pip check`, `python -m ruff check .`, `python -B -m pytest tests -q --tb=short` | `No broken requirements found.` · `All checks passed!` · `205 passed in 1.51s` |
| Frontend, `npm run lint`, `npm run typecheck`, `npm run build` | ESLint with zero warnings allowed passed. `tsc --noEmit` passed. Next.js 16.5.3 built and checked types. |
| Frontend, `npm run test:e2e` | `36 passed (13.7s)` in headless Chrome. Fresh navigation through the offline diff took 194 ms at 1440 px and 189 ms at 390 px. The model replay took 146 ms and 137 ms respectively. Single local observations with production server already running. |
| Root, `make demo` and `make api` in separate terminals | Served loopback ports 3001 and 8000. Health returned provider false and execution false. |
| Frontend, `node scripts/live-smoke.mjs` | [Live Click result](live-public.txt) passed pinned source, lookup, page reload and viewport checks. Desktop cache miss 9880 ms. Mobile cache hit 833 ms. |
| Root, `make evaluate` | Exit 0. `35 task records, manifest verified.` 15 pilot and 90 evaluation assignments. Identical top-three rankings and byte-identical quote audit. |
| Root, `GROUNDWORK_MODEL=qwen2.5-coder-1.5b-q4_k_m make evaluate-model` | [Results and configuration](benchmark/README.md). Exit 2 because 12 drafts await independent testing. The reports retain candidates awaiting a trusted runner. |

### Coverage and gaps

* [Integration cases](../backend/tests/test_workbench.py) use FastAPI, real temporary SQLite and Git with controlled GitHub and model responses. They cover branch changes, explicit revisions, cache mismatch, concurrent users, refresh, restart, expiry, errors and cancellation. [Draft tests](../backend/tests/test_drafting.py) cover paths, anchors, byte identity, invalid output, scope, retries and timeouts. [Benchmark tests](../backend/tests/test_benchmark.py) use synthetic before/after outcomes with real test-key signature checks. No synthetic task contributes to the historical scores.
* [Browser tests](../frontend/e2e/review.spec.ts) prohibit backend traffic for the example and stub success, stale IDs, invalid input, incomplete streams, rate limiting, timeouts, cancellation and provider failures elsewhere. They check console and request errors, reduced motion, keyboard use, contrast and horizontal overflow. [Screenshots](../frontend/evidence/) were visually inspected at both widths. These checks do not certify accessibility or real-device performance.
* During result packaging, a temporary helper in the ignored scratch directory caused Python to resolve the standard library name `types` to the previously saved Click source. Import stopped during the module's own imports at line 9. No Click function, target test or generated patch ran. The file digest matched the pinned recording. The three saved source files and cached bytecode were moved to non-importable data filenames. Subsequent packaging used `python -IB`. Keep any future downloaded text outside import paths. The product and benchmark process source as data.
* No trusted sandbox, pinned environment images, independent signing service or developer observations were available. No historical tests, paid OpenAI requests, public PRs or deployments were attempted. The [review protocol](benchmark/reviewers.md) remains pending.

## Local release and rollback

1. In a clean checkout follow [setup](../README.md), run `make check`, then run the offline demo without an API. Verify the checks, download label, links and mobile layout.
2. Start a single no-key API process and run the live smoke. Confirm that the pinned SHA is correct. Test expired snapshots and failure responses. Keep the browser and server changes together because the API contract changed.
3. Verify `git diff --check 6e039ca..HEAD`, `git status --short` and the [changed paths](changed-lines.txt). Review client configuration, origin allowlist, dependency warnings, telemetry destination, cache retention and secrets. Keep traces, raw patches, databases, model weights and evaluation data out of Git.
4. Before public exposure, enforce request-size and abuse controls at the edge, validate storage isolation, monitor rate limits and review authenticated access to any billable provider. Per-process budgets and CORS are insufficient as public access controls. Require a separately authorized staging and production rollout. The hosting configuration has no live deployment validation.
5. For local rollback, stop the processes with Ctrl-C. Preserve the current checkout and its database. From the repo root run the command below, with a new destination if needed. This was rehearsed in the clean clone. The new worktree had an empty status and exactly the original SHA.

```sh
git worktree add --detach ../groundwork-original 6e039ca1a8dd403d3babb071a49da400184fa1d1
git -C ../groundwork-original rev-parse HEAD
```

Use separate dependencies and storage for the previous version. If a future authorized deployment needs rollback, restore the previous frontend and API build pair and their corresponding configuration together. Keep the workbench database separate. No production state changed in this work.
