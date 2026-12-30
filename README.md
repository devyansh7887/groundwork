# Groundwork

Groundwork helps first-time contributors understand a public GitHub project, choose a bug, turn an edit into a Git patch and prepare a tested pull request. The browser reads public GitHub data. You keep control of your code, tests and GitHub account.

[**Explore a repository or issue**](https://thegroundwork.vercel.app/) · [Verified repair demo](https://thegroundwork.vercel.app/#xarray/0/code/diff) · [Benchmark dashboard](https://thegroundwork.vercel.app/#benchmark) · [Engineering deep dive](ENGINEERING_DEEP_DIVE.md)

**[Engineering case study · 108 new tasks](docs/phase4/README.md)** — The local Python ranker found a changed file in the top three on **93/108** tasks (86.1%), compared with 85/108 for lexical search. On the 89 tasks that changed existing Python lines, the excerpts showed at least one changed line on **41/89**. These are navigation results. The browser uses a separate ranking method.

**[Merged contribution · JudgeSense #94](https://github.com/rohithreddybc/judgeSense/pull/94)** — During an AI-assisted walkthrough, Groundwork surfaced the scorer and compared failing and passing test reports. Groundwork’s author submitted a fix for spaces around prediction IDs and a regression test. All four [CI jobs](https://github.com/rohithreddybc/judgeSense/actions/runs/52729313980) passed. The maintainer merged the fix and closed [issue #89](https://github.com/rohithreddybc/judgeSense/issues/89). [See what the app found and where it fell short](docs/phase4/README.md#judgesense-from-issue-to-merged-patch).

**First visit?** Paste `https://github.com/anomalyco/blood`. Read the project introduction and follow the links to the source and contribution instructions. Filter open issues by label or assignment, then select one. You can also paste an issue URL directly. [Blood #6244](https://github.com/anomalyco/blood/issues/6244) is a closed example to practice with. Compare the report with [the merged fix](https://github.com/anomalyco/blood/pull/6357).

Choose **Explore the project map** for a reading path through the repository. **Find issues that fit my skills** ranks the loaded issues by your experience, language, time and preferred contribution. Reasons are estimates from public metadata. Check whether a maintainer welcomes the work.

Use **Save on this device** on a personal browser to keep the pinned snapshot, notes, patch versions, test sketch, reports and PR draft. Return through **My contributions**. Recheck availability and reconfirm the results after resuming. The export is a readable JSON backup. Browser storage has a size limit and clearing site data removes saved work.

**What the numbers mean.** The public website uses in-browser search rules. The model scores below measure a separate local pipeline. [Phase 3 validation](docs/phase3/validation.md) covers three new repositories including a focused Tablib regression.

## Take a bug from report to pull request

1. Check the issue state, assignees and related PRs. Groundwork reads the first 100 timeline events when available. Confirm availability in the discussion. Closed or archived work is for practice.
2. Review the project instructions, fork into your own account with the same repository name, and follow the pinned checkout commands. Use Git, Python 3.10+ and the project toolchain in an isolated environment.
3. Inspect the [local helper](frontend/public/groundwork-check.py). Adapt the starter test with real inputs and expected values. Stage only the regression at the starting commit and record its failing command. Keep this test unchanged and make the fix in a separate file. Run only code you trust. The helper invokes your command directly and provides no sandbox.
4. In **Make a fix**, optionally import a one-block patch from the local workbench. Check the original lines, edit one or more source excerpts. Review the diff and download `groundwork.patch`. Put it one folder above your checkout. From the project root, run `git apply --check ../groundwork.patch` before `git apply ../groundwork.patch`. If Git rejects it, edit locally. Review and commit the fix with the regression test. Treat any patch from the issue as untrusted. Credit its author.
5. Run the same command on your clean commit. Import both small JSON reports locally. They contain arguments, tracked paths and file fingerprints. Pytest, unittest and JUnit reports compare individual outcomes. Scripts and other commands can provide weaker file and exit-status evidence. With a custom JUnit runner, move the first XML aside and reuse the same runner arguments and XML location. Keep secrets out of commands. Exit codes and local files are self-reported evidence. Check failures, skipped tests, project requirements and CI yourself.
6. Review the draft and push the tested commit to your fork. Groundwork checks the open issue, upstream repository, fork parent and branch SHA through public GitHub reads. Edit the title and description and save `pull-request.md`. Open the comparison to submit on GitHub, or use the generated `gh pr create --draft` command with an authenticated GitHub CLI in a clean directory containing your saved draft. Running that command publishes a draft PR. Review CI and mark it ready when it passes. Use **Track a public PR** to check the latest commit, CI and reviews. No credentials go to Groundwork.

You’ll need basic Git skills and enough familiarity with the project language to write a test and check the fix. Only someone with merge permissions can accept the PR upstream. The guide uses rules, issue sections, file matches and project manifests. It cannot establish the root cause or write a reliable fix for every issue. The full workflow targets reproducible bugs with a failing regression. Save the guide and reports before leaving the page.

### What the browser checks

The project overview uses public metadata, a pinned README when available and links from the file tree. Issues load in pages of 30 GitHub results with pull requests filtered out. Ranking samples up to 24 source files (4 MiB total) by path, terms, definitions and line references. Git blob IDs verify the excerpts. The editor supports ordinary UTF-8 source paths and LF line endings. Keep a local copy of your work. Unsaved work can disappear on refresh. The browser may also check a README, a contribution guide and a package manifest up to 256 KiB each. GitHub anonymous request limits apply.

The [browser test](frontend/portfolio-tests/contribution.spec.ts) uses a real temporary Git repository and a Python regression. It simulates GitHub reads and never publishes a PR. The [private local workbench](frontend/README.md) separately supports optional model drafts.

## Recorded model evaluation

In the local hybrid evaluation on 30 historical issues across six Python projects, Groundwork ranked a file changed by the accepted fix in the **top three 24 times (80% Recall@3)**. The larger model produced patches that applied on **13/30 issues**, up from **3/30**. Independent tests confirmed **two repairs** in that comparison.

![Groundwork showing the recorded xarray repair, source evidence and verification results](frontend/evidence/desktop-portfolio.png)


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

**[Follow-up verification](docs/phase4/verification.md)** resolved three of the nine historical unknowns as regression failures. The current totals across the 16 applicable patches are **2 verified, 8 failed and 6 unknown**. See [model costs and published coding-agent comparisons](docs/phase4/agents.md). The table above preserves the original run.

The three outcome columns partition the applicable patches. The other 44 assignments produced no applicable patch. Both runs incurred **$0 in API fees**. Hardware and electricity costs were unmeasured. [Protocol, timings and token counts](docs/phase2/continuation/README.md)

- **Verified.** The 7B patches for xarray and [SymPy #12092](https://github.com/sympy/sympy/issues/12092) passed 33/33 and 44/44 checks. A separate historical 1.5B patch for [pytest #6189](https://github.com/pytest-dev/pytest/issues/6189) passed 73/73. That third repair is outside the paired comparison.
- **Applied but failed.** On [Sphinx #8452](https://github.com/sphinx-doc/sphinx/issues/8452), the 7B patch preserved all 17 existing tests but failed the regression. The accepted fix passed all 18.
- **Partial evidence.** For xarray PR 6461, controls originally skipped 89 tests. With Dask installed, the 1.5B patch failed the regression and the 7B candidate still failed collection.

## Run locally

Use Git, Make, Node.js 24, npm 11 and Python 3.11. Run commands from the repository root.

```sh
(cd frontend && npm ci && npm run build:portfolio && npm run preview:portfolio)
```

Open the [browser contribution app](http://127.0.0.1:3192/). For the interactive [workbench](http://127.0.0.1:3001/), run `make demo` and choose **Open example**. The Click example uses a hand-authored patch.

For the separate model-assisted workbench, start the local API in a second terminal. GitHub may rate-limit anonymous requests.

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

The [108-task evaluation](docs/phase4/README.md) covers four Python repositories. Performance on other projects, end-to-end repair accuracy on the new tasks and developer time saved remain open questions. Priorities are to improve within-file selection, resolve incomplete test environments and run the [developer study](docs/phase3/validation.md#measuring-beginner-outcomes).

## Licensing

Original Groundwork code uses the [MIT License](LICENSE). See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md). Third-party materials retain their own terms. The bundled source excerpts retain their respective [xarray](frontend/public/xarray-license.txt), [pytest](frontend/public/pytest-license.txt) and [Click](frontend/public/click-license.txt) license notices.

## Static releases

Git deployments are disabled in `frontend/vercel.json`. Use the `frontend` root, Other framework, `npm ci`, `npm run build:portfolio` and `portfolio/out`. Verify a preview before promoting it in Vercel. To roll back, open **groundwork_app → Deployments**, select the last known good production deployment, choose **Instant Rollback** and recheck the public URL. The backend is outside this release.
