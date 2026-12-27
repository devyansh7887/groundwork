# Groundwork web client

For a developer new to a Python project, the first useful result is a line of code they can inspect alongside the issue. The simplest baseline is a direct link to a GitHub file. The workbench adds ranked alternatives, an exact pinned excerpt, a reviewable draft and separate outcomes for each check.

The separate [public browser app](portfolio/app/Workbench.tsx) introduces the repository, filters issues and offers a [patch editor](portfolio/app/PatchEditor.tsx) and [PR composer](portfolio/app/Contribution.tsx). Run `npm ci && npm run build:portfolio && npm run preview:portfolio` and visit [port 3192](http://127.0.0.1:3192). See the [contribution workflow](../README.md#take-a-bug-from-report-to-pull-request).

## Local workbench acceptance criteria

- The initial page and one-click example show a pinned issue, file evidence, diff and checks without any backend or model calls. Measure time to usable content in a production build at desktop and 390px.
- Follow an issue URL or a repository URL with an optional issue number and pinned revision through progress and result. Distinguish partial data, errors and cancelled work. Never assume any repository test passed.
- Use only the analysis ID for follow-ups. Links point to the exact SHA. Keep file and view selection through browser navigation. Show provider and sandbox limitations.
- Check keyboard navigation, reduced motion, automated contrast, viewport overflow, console messages and request failures on both screen sizes. Exercise successful and failed workflows in Playwright with offline stubs.

## Example provenance

[Click issue 3903](https://github.com/pallets/click/issues/3903) names the [source commit](https://github.com/pallets/click/tree/2247b35ea1c47c727d7a06e51fa280e12a863ff6) used here. The title and description in the example are our paraphrase of the public report at preparation time. The file selection, diagnosis, negative claim and patch are authored teaching material. The excerpt bytes come from that commit, with the [Click license](public/click-license.txt) retained. The example measures neither model performance nor historical benchmark accuracy. No repository code is executed.

Run `python3 scripts/record_example.py` to fetch those three files again. The script verifies the pinned SHA-256 values, checks the unused flag by literal inspection, builds a diff using Python's standard library and runs only `git apply --check` against the pinned target in a temporary directory. It rewrites [the recording](src/example.json), including the measured timing. The stored check took 10 ms. It does not establish that the draft fixes the issue.

## Local use

Run these commands from the frontend directory with Node 24 and npm 11.

~~~sh
npm ci
npm run demo
~~~

Open [the local app](http://127.0.0.1:3001). Choose **Open example**, then **Draft diff** and **Checks**. On desktop these checks appear on the right. This path needs only the local frontend server once dependencies are installed. Real issue requests go to `http://localhost:8000` by default. Set `NEXT_PUBLIC_API_URL` before building to change the API origin. Keep secrets out of client configuration.

## How the client works

- [Page](src/app/page.tsx) owns the input, stream cancellation, progress and loaded snapshot. [Navigation](src/navigation.ts) uses fragments for analysis ID, file position, mobile panel and source or diff selection. The tab can restore an analysis on reload. Draft text and question responses are held in component memory. Save a draft before leaving the review.
- [API](src/api.ts) validates response types, IDs, line spans and revision identity. [Review](src/components/Review.tsx) merges draft checks with source checks. [Editor](src/components/Editor.tsx) renders untrusted content as text, with simple syntax highlighting and encoded commit links.
- The local workbench redirects the old analysis URL home. Both interfaces keep GitHub writes outside the browser. Only the user runs the optional publishing command.
- [Styles](src/app/globals.css) use a three-column layout above 940px and a single panel below. All fonts and graphics are local. Long code wraps on small screens. JavaScript and TypeScript support source review only.

## Reproduce checks

~~~sh
npm run lint
npm run typecheck
npm run build
# Linux CI. On macOS the config uses the locally installed Google Chrome.
npx playwright install --with-deps chromium
npm run test:e2e
~~~

`RECORD_UI=1 npm run test:e2e` refreshes the [screenshots](evidence/). The suite starts its own production server on port 3191 and expects default API settings. It blocks non-local requests for the example, stubs live data and failures, and checks keyboard operation, console errors, request failures, contrast and viewport overflow. Automated axe checks cover the example at three stages. They do not establish full accessibility.

[Recorded local run](evidence/playwright.txt) on macOS arm64, Node 24.24.0, npm 11.6.2, Next 16.5.3 and headless Chrome 159.0.8154.113 passed all 30 browser cases in 12.2 seconds. Lint reported zero warnings or errors. TypeScript and the production build passed. The original UI had 97 ESLint errors and 48 warnings. Its standalone TypeScript check passed, and its build succeeded on a regular Node runtime with type validation disabled.

| Viewport | Fresh navigation to visible diff | Open example after keyboard activation |
| --- | ---: | ---: |
| 1440 × 960 | 186 ms | 5 ms |
| 390 × 844 | 189 ms | 25 ms |

Each value is a single Playwright observation against a running local production server. Fresh navigation includes loading the page in a new browser context and clicking both controls. Mobile uses viewport and touch emulation. No throttling, model latency or network round trip to GitHub is included.

## Release recheck

The [clean checkout](evidence/release-checks.txt) at b378839 ran 34 browser cases in 21.0 seconds, including stale refresh and missing citation SHA rejection on both viewports. Fresh navigation to the diff took 304 ms on desktop and 314 ms on emulated mobile while another local workload was running. The original 30-case recording above documents the screenshots. The [separate keyless live test](evidence/live-b378839.txt) used real Chrome, the local API and the pinned Click issue. Source, lookup and reload passed. Desktop cache miss took 2849 ms, mobile hit 841 ms. These observations are individual runs.

## Recorded model run

[Model replay](http://127.0.0.1:3001/#recording/0/code/diff) opens a separate offline example from a live read of [pytest issue 6189](https://github.com/pytest-dev/pytest/issues/6189) with the graph arm at [3a668ea6](https://github.com/pytest-dev/pytest/tree/3a668ea6ff24b0c8f00498c3144c63bac561d925). The API at dfa4755 used Qwen2.5-Coder 1.5B Q4_K_M, produced a one-line replacement in one attempt and applied it to pinned bytes. The original live request had no test runner. A [later isolated replay](../docs/phase2/runtime-pytest.json) passed all 73 selected tests after the patch, up from 72. The recorded checks still show the original request's limitations. This case was already in the benchmark. The replay adds no new task or solve.

[Recording](src/recording.json) includes the first three of eight live source windows in their original order, the real patch, scope warning, token count and check results. We paraphrased the issue and wrote the explanatory summary. Server IDs, raw issue body, other results and edges are omitted. All three excerpts were compared against the pinned archive and the [MIT license](public/pytest-license.txt) is included. The [live response metadata](../docs/live-model.json) and [trace](../docs/live-model-trace.jsonl) identify the exact request. Compare the downloaded SHA-256 to the graph draft for pytest-dev__pytest-6202 in the [benchmark rows](../docs/benchmark/release-locked.jsonl). GitHub issue and PR numbers differ.

The [updated screenshot run](evidence/recorded-final.txt) passed 36 browser cases in 14.0s, including SHA-256 verification of the offline model download, source links, reload, accessibility and no external traffic. Fresh model replay took 143 ms desktop and 126 ms mobile on a running production server. The Click diff took 186 ms and 190 ms. Both use the same viewport and measurement protocol as above.

## Public issue workbench and recorded demos

From this directory with dependencies installed, run the following with ports 3191 and 3193 free for browser tests. The final command keeps the static preview open on 3192.

~~~sh
npm run lint && npm run typecheck && npm run build
npm run build:portfolio
RECORD_UI=1 npm run test:portfolio
npm run test:e2e
npm run preview:portfolio
~~~

Open the [browser workbench](http://127.0.0.1:3192/), [verified xarray repair](http://127.0.0.1:3192/#xarray/0/code/diff), [historical pytest replay](http://127.0.0.1:3192/#recording/0/code/diff) or [benchmark](http://127.0.0.1:3192/#benchmark). The static entry point in `portfolio/` uses the shared review and benchmark views with bundled examples. Repository exploration reads metadata, the default branch, the tree and open issues from GitHub. Selecting an issue uses the pinned tree to fetch raw source. A direct issue URL also works. The demo and benchmark run offline after page load. The local workbench requests hybrid ranking for new analyses and requires an exact arm match. Historical replays keep their original ranking method.

The [desktop](evidence/desktop-benchmark.png) and [mobile](evidence/mobile-benchmark-method.png) dashboard separate sampling (28/30) from hybrid top-three accuracy (24/30) and excerpt coverage (12/113 changed old lines). The frozen study matched 3/52 changed functions. A [source alignment audit](../docs/phase2/localization.md) gives 3/49 functions and 8/113 lines on the same issues. Keyword and lexical search scored 9/30 and 22/30. The paired interval includes zero. No functional outcome follows from a ranking. The 30 historical cases and 30 held-out cases stay separate. From the full repository, `npm run evidence:check` checks the public extract against 90 historical rankings, 12 applicable patches, the replay, 210 held-out rankings, 60 model records and linked runtime outcomes. Only regenerate via `npm run evidence:refresh` after reviewing changes to report inputs.

The [desktop](evidence/desktop-model-results.png) and [mobile](evidence/mobile-model-results.png) comparison combines the original five pairs and [25 additional pairs](../docs/phase2/continuation/README.md). Retrieval outcomes had already been inspected. Of 13 applicable 7B patches, xarray #4627 and SymPy #12092 passed all selected tests, four failed regressions and seven remain unknown. Of three applicable 1.5B patches, one failed and two remain unknown. Sphinx #8452 illustrates the distinction. The 7B edit preserved 17 tests while leaving the reported regression unresolved.

Final local checks passed lint, TypeScript, both production builds, 44 workbench browser tests in 18.7 seconds and 14 portfolio tests in 10.9 seconds. Static pytest navigation through keyboard activation of Source took 100 ms desktop and 124 ms emulated mobile in a single local run. Browser coverage includes simulated API responses, stale ranking rejection, unavailable runtime checks, a download digest, automated accessibility checks and blocked outbound requests. These timings do not measure comprehension.

For a future static release, select `frontend/` as the Vercel root and use [vercel.json](vercel.json). Deploy only `portfolio/out`. The export check rejects workbench endpoints in generated text assets. Review the headers, license links, offline replay and benchmark in a preview before any promotion. Keep the last verified static deployment available for rollback.

The [recovery log](evidence/phase2-recovery.txt) includes a separate `node scripts/live-smoke.mjs` run against the provider-off API on port 8000 and production frontend on 3001. Hybrid retrieval returned the pinned Click source, lookup and reload at both widths. The desktop cache miss took 8,371 ms and the mobile cache hit took 854 ms. Neither request generated a draft.
