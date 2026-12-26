# Groundwork

Groundwork helps developers trace a GitHub issue to the code that needs changing. It ranks files at a pinned commit, shows exact source lines and can draft a Python patch for review.

[**Explore a repository or issue**](https://thegroundwork.vercel.app/) · [Verified repair demo](https://thegroundwork.vercel.app/#xarray/0/code/diff) · [Benchmark dashboard](https://thegroundwork.vercel.app/#benchmark) · [Engineering deep dive](ENGINEERING_DEEP_DIVE.md)

In the local hybrid evaluation on 30 historical issues across six Python projects, Groundwork ranked a file changed by the accepted fix in the **top three 24 times (80% Recall@3)**. The larger model produced patches that applied on **13/30 issues**, up from **3/30**. Independent tests confirmed **two repairs** in that comparison.

![Groundwork showing the recorded xarray repair, source evidence and verification results](frontend/evidence/desktop-portfolio.png)

Paste a repository such as `https://github.com/anomalyco/blood` to browse its default branch, find files and select an open issue. GitHub returns issues and pull requests together in batches of 30. Groundwork filters out pull requests and lets you load more. You can also paste an individual issue URL.

The public workbench reads up to 24 source files (4 MiB total) directly from GitHub. It supports Blood, C/C++, Go, Java, JavaScript, Python, Rust and TypeScript. Selecting an issue reuses the repository’s pinned tree and issue data. Large trees may be truncated or exceed browser limits. Browser ranking uses paths, issue terms, definitions and traceback hints. The browser checks each displayed file against its Git blob ID. Results stay in memory and disappear on refresh. GitHub’s anonymous limits apply. The benchmark measures the separate local Python pipeline. Run that pipeline locally for hybrid retrieval and optional model drafts. The demo replays recorded runs. [Mobile view](frontend/evidence/mobile-portfolio.png) · [Model comparison](frontend/evidence/desktop-model-results.png)

## Take a bug from report to pull request

1. Check the issue state, assignees and related PRs. Groundwork reads the first 100 timeline events when available. Confirm availability in the discussion. Closed or archived work is for practice.
2. Review the project instructions, fork into your own account with the same repository name, and follow the pinned checkout commands. Use Git, Python 3.10+ and the project toolchain in an isolated environment.
3. Inspect the [local helper](frontend/public/groundwork-check.py). Stage the new regression test at the starting commit and record its failing command. Run only code you trust. The helper invokes your command directly and provides no sandbox.
4. Make your own change, review the staged diff and commit the fix with the regression test. Treat any patch from the issue as untrusted. Credit its author.
5. Run the same command on your clean commit. Import both small JSON reports locally. They contain arguments and tracked paths. Keep secrets out of commands. Exit codes and local files are self-reported evidence. Check failures, skipped tests, project requirements and CI yourself.
6. Review the draft and push the tested commit to your fork. Groundwork checks the open issue, upstream repository, fork parent and branch SHA through public GitHub reads. The final link opens GitHub’s comparison. You review and submit on GitHub. No credentials go to Groundwork.

The guide uses rules, issue sections, file matches and project manifests. It cannot establish the root cause or write a reliable fix for every issue. The full workflow targets reproducible bugs with a failing regression. Save the guide and reports before leaving the page.

## Walk through a verified repair

1. **Reproduce the bug.** In [xarray #4627](https://github.com/pydata/xarray/issues/4627), changing attributes on a merged dataset also changed the first input. The original revision passed 32 of 33 selected tests.
2. **Inspect the source.** The override branch in [`merge_attrs` at line 504](https://github.com/pydata/xarray/blob/a41edc7bf5302f2ea327943c0c48c532b12009bc/xarray/core/merge.py#L504) returned the first input’s dictionary directly. Qwen2.5-Coder 7B proposed returning a shallow copy. Open the demo to inspect and download the diff.
3. **Check the outcome.** The accepted fix and the generated patch each passed **33/33** in separate Linux guests. The [test records](docs/phase2/runtime.md) cover the reported regression and 32 existing checks. Full-suite compatibility remains untested.

## Architecture and agent workflow

```mermaid
flowchart LR
  I[Public issue and commit] --> S[Bounded source sample]
  S --> R[Rank files and verify excerpts]
  R --> W[Local workbench]
  R --> D[Optional Python draft]
  D --> G[Static checks and Git apply]
  G --> W
  G -. Reviewed benchmark patches .-> V[Offline Linux test runner]
  V --> P[Recorded results in static portfolio]
```

- **Find evidence.** The [sampler](backend/ingestor.py) reads up to 128 files and 4 MiB. [Hybrid retrieval](backend/retrieval.py) uses issue terms, symbols, traceback locations, test hints and static code relationships. Each [citation](backend/evidence.py) must match the source bytes and line range at the pinned revision.
- **Draft an edit.** The [structured solver](backend/contribution_drafter.py) starts with up to three numbered Python excerpts. It can make one correction. Local checks validate edit anchors, construct the diff and verify the bytes Git would produce. The workbench never executes target code or submits changes.
- **Verify independently.** The [offline evaluator](docs/phase2/runtime.md) keeps reference fixes and evaluator tests away from the model. It requires the original to reproduce the failure, the accepted fix to pass, and the candidate to pass every selected regression and preservation test. Missing or skipped tests can leave the outcome unknown.

**Stack** · Next.js, React and TypeScript for the UI · Python, FastAPI and SQLite for the local API · Python AST and Tree-sitter for source analysis · llama.cpp for local inference · OpenTelemetry for traces · pytest and Playwright for tests.

## Benchmark results

### Finding the right file

The [retrieval audit](docs/phase2/retrieval-audit.json) covers **420 assignments** across seven retrieval methods, 30 development issues and 30 additional [SWE-bench Verified issues](docs/phase2/heldout.md). Results below use only the additional 30. A hit means at least one file changed by the accepted patch appeared within the rank cutoff.

| Method | Target in sample | Ranked first | Top three |
|---|---:|---:|---:|
| Keyword baseline | 27/30 | 5/30 | 9/30 |
| Lexical | 27/30 | 14/30 | 22/30 |
| Graph | 27/30 | 14/30 | 22/30 |
| Hybrid | 28/30 | 22/30 | 24/30 |

The [paired interval](docs/phase2/retrieval-heldout.report.json) for hybrid’s top-three improvement over lexical includes zero. Finding the right lines remains harder. After correcting stale diff coordinates, the [source audit](docs/phase2/localization.md) found only **8 of 113 changed pre-fix lines** in the top three excerpts.

### Comparing local models

Both models received the same issues, cached inputs and two-call limit. The **60 assignments** include a continuation after inspecting retrieval results and the first five pairs. This was an exploratory comparison on a known cohort.

| Qwen2.5-Coder | Applicable patches | Verified | Regression still failed | Unknown | Median time per issue |
|---|---:|---:|---:|---:|---:|
| 1.5B | 3/30 (10%) | 0 | 1 | 2 | 3.74 s |
| 7B | 13/30 (43.3%) | 2 | 4 | 7 | 12.42 s |

The three outcome columns partition the applicable patches. The other 44 assignments produced no applicable patch. Both runs incurred **$0 in API fees**. Hardware and electricity costs were unmeasured. [Protocol, timings and token counts](docs/phase2/continuation/README.md)

- **Verified.** The 7B patches for xarray and [SymPy #12092](https://github.com/sympy/sympy/issues/12092) passed 33/33 and 44/44 checks. A separate historical 1.5B patch for [pytest #6189](https://github.com/pytest-dev/pytest/issues/6189) passed 73/73. That third repair is outside the paired comparison.
- **Applied but failed.** On [Sphinx #8452](https://github.com/sphinx-doc/sphinx/issues/8452), the 7B patch preserved all 17 existing tests but failed the regression. The accepted fix passed all 18.
- **Unresolved.** For xarray PR 6461, controls skipped 89 tests. The 7B candidate also failed test collection. Neither model received a valid functional verdict.

## Run locally

Use Git, Make, Node.js 24, npm 11 and Python 3.11. Run commands from the repository root.

```sh
(cd frontend && npm ci && npm run build:portfolio && npm run preview:portfolio)
```

Open the [static portfolio](http://127.0.0.1:3192/). For the interactive [workbench](http://127.0.0.1:3001/), run `make demo` and choose **Open example**. The Click example uses a hand-authored patch.

To analyze public repositories, start the local API in a second terminal. GitHub may rate-limit anonymous requests.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt -r backend/bench/requirements.txt
make api
```

Drafting is off by default. JavaScript and TypeScript support source review only. See [local model setup](docs/phase2/models/README.md), [configuration](backend/.env.template) and [operations](docs/phase2/operations.md).

## Reproduce the checks

With the dependencies installed and the virtual environment active, verify the saved outcomes and regenerate the paired report without inference. A matching report produces no diff.

```sh
(cd backend && python -B -m bench.outcomes)
python -IB docs/phase2/continuation/report.py | diff -u docs/phase2/continuation/results.json -
```

Run `make check` with Chrome on macOS or install Chromium on Linux first with `(cd frontend && npx playwright install --with-deps chromium)`. The [recorded clean run](docs/phase2/release.md) passed **375 tests** across 317 backend, 44 workbench and 14 static portfolio cases. Workbench browser tests use controlled API responses.

For the retrieval audit, populate both cohorts before checking the saved assignments. The first two commands download missing pinned public data.

```sh
make evaluate
(cd backend && python -B -m bench.phase2 --fetch)
(cd backend && python -B -m bench.phase2_audit)
```

See the [retrieval protocol](docs/phase2/retrieval.md) and [historical baseline](docs/benchmark/README.md). Full VM replay requires private draft files, cached inputs and Apple Silicon. The public checkout supports inspection of the saved outcomes.

## Limitations and next steps

The small public sample cannot establish performance on unseen repositories or developer time saved. Priorities are to improve within-file selection, reduce repeated rejected edits, reproduce incomplete test environments and evaluate on untouched issues. A [developer study](docs/phase2/usability.md) remains pending.

## Licensing

This repository does not include a project-wide license. The bundled source excerpts retain their respective [xarray](frontend/public/xarray-license.txt), [pytest](frontend/public/pytest-license.txt) and [Click](frontend/public/click-license.txt) license notices.

## Static releases

Git deployments are disabled in `frontend/vercel.json`. Use the `frontend` root, Other framework, `npm ci`, `npm run build:portfolio` and `portfolio/out`. Verify a preview before promoting it in Vercel. To roll back, open **groundwork_app → Deployments**, select the last known good production deployment, choose **Instant Rollback** and recheck the public URL. The backend is outside this release.
