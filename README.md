# Groundwork

**Find where a GitHub issue needs fixing.** Paste a public issue URL, open the relevant source at a specific commit and inspect what each check actually established. Groundwork ranks likely edit locations. Python drafting is experimental and off by default.

![Groundwork showing Click issue 3903, the file and line in question, and the results of individual checks](frontend/evidence/desktop-home.png)

[Mobile view](frontend/evidence/mobile-home.png) · [Recorded model draft](frontend/evidence/desktop-replay.png) · [Benchmark and raw results](docs/benchmark/README.md) · [Verification and release notes](docs/verification.md)

## Inspect the independent results

[Open the local read-only portfolio](http://127.0.0.1:3192/) · [Benchmark](http://127.0.0.1:3192/#benchmark) · [Engineering deep dive](ENGINEERING_DEEP_DIVE.md) · [Reproduction and limitations](docs/phase2/runtime.md)

Run `cd frontend && npm ci && npm run build:portfolio && npm run preview:portfolio`. The export needs no API, keys or model. It opens on [xarray #4627](https://github.com/pydata/xarray/issues/4627). Qwen2.5-Coder 7B proposed copying a dictionary. The pre-fix revision passed 32 of 33 selected tests. The accepted and generated changes both passed 33. A separate historical pytest draft passed 73 of 73. These are independent local checks on pinned examples. The live workbench never runs arbitrary repository code.

![Recorded xarray patch with its supporting evidence](frontend/evidence/desktop-portfolio.png)

On [30 fresh issues across six projects](docs/phase2/heldout.md), the target appeared in the top three for 9 keyword, 22 lexical, 22 graph and 24 hybrid runs. Hybrid ranked the right file first 22 times, sampled it 28 times and exposed just 12 of 113 changed old lines. [The paired interval](docs/phase2/retrieval-heldout.report.json) includes zero improvement over lexical. Keep the issue and the evidence open side by side.

The [alignment audit](docs/phase2/localization.md) found stale diff coordinates. After matching the actual pre-fix text, the same windows show 8/113 changed lines and 3/49 changed functions. Function localisation is the main open problem.

| Same 30 issues | Applicable | Verified | Failed regression | Unknown among drafts | Median issue time |
|---|---:|---:|---:|---:|---:|
| Qwen2.5-Coder 1.5B | 3 | 0 | 1 | 2 | 3.74 s |
| Qwen2.5-Coder 7B | 13 | 2 | 4 | 7 | 12.42 s |

[Both cohorts](docs/phase2/continuation/README.md) used the same two-call budget and cached inputs. The comparison continued an inspected set. Xarray and [SymPy #12092](https://github.com/sympy/sympy/issues/12092) passed all selected tests. The historical pytest result is separate. Inspect [the comparison](frontend/evidence/desktop-model-results.png), [mobile view](frontend/evidence/mobile-model-results.png), [VM outcomes](docs/phase2/runtime.md) and [redacted trajectories](docs/phase2/trajectories.md). The clean build passed 317 backend and 58 browser tests.

## Try it in a minute

From the project root, use Node 24 and npm 11. Install packages once, then run the example with just `make demo`. The local frontend includes its fonts, example and source excerpts. The example requires no API, external network or model after install.

```sh
(cd frontend && npm ci)
make demo
```

1. Open [the workbench](http://127.0.0.1:3001) and choose **Open example**. Click issue 3903 describes a failed write replacing the original file.
2. Inspect `_AtomicFile.close` at lines 466–471. The signature takes `delete`. The body calls `os.replace` without reading it. Compare the next excerpt with the call site.
3. Select **Draft diff** to inspect the proposed branch on `delete`. Open **Checks** on mobile. Git could apply this hand-authored change. No upstream tests ran. The data and [recording script](frontend/scripts/record_example.py) are separate from the model evaluation.
4. Choose **New analysis**, then [**Model replay**](http://127.0.0.1:3001/#recording/0/code/diff). Inspect the actual Qwen draft from [pytest issue 6189](https://github.com/pytest-dev/pytest/issues/6189). It removes a string replacement at line 289. The offline download matches the [live API digest](docs/live-model.json). The issue and explanation are paraphrased. The first three pinned excerpts and the draft include [licensed pytest code](frontend/public/pytest-license.txt). The [later independent replay](docs/phase2/runtime-pytest.json) reproduced the original failure and passed all 73 selected checks.

The Click example uses a paraphrase, an authored diagnosis and a synthetic draft alongside real, [licensed](frontend/public/click-license.txt) source from [the pinned Click commit](https://github.com/pallets/click/tree/2247b35ea1c47c727d7a06e51fa280e12a863ff6). [See the recording details](frontend/README.md). The live workflow may rank different files.

## Analyze a public repository

Keep the web server running. In another terminal at the project root, use Git, Make and Python 3.11 with pip. Python 3.12 was also used for the original benchmark.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt -r backend/bench/requirements.txt
make api
```

Open [the app](http://127.0.0.1:3001) and paste `https://github.com/pallets/click/issues/3903`. To repeat the live smoke test, enter `2247b35ea1c47c727d7a06e51fa280e12a863ff6` under **Options**. Leaving it blank resolves the current default branch. A repository URL also works, with an optional issue number. Only public repositories are supported. GitHub may rate-limit anonymous access.

The API binds to [127.0.0.1 on port 8000](http://127.0.0.1:8000/api/health). The default web build calls `http://localhost:8000`. Set `NEXT_PUBLIC_API_URL` before building for another API origin and allow the exact web origin in `GROUNDWORK_ORIGINS`. Run the API from one process. Environment variables come from the server process. No dotenv file is loaded.

### Optional local drafting

Start a trusted loopback model following the [inference instructions](docs/benchmark/README.md#exact-inference-setup), then restart the API with its exact model alias. Groundwork uses structured JSON at `127.0.0.1:8089/v1/chat/completions`. Keep the model server local and stop it when finished.

```sh
mkdir -p .local
GROUNDWORK_PROVIDER=local GROUNDWORK_MODEL=qwen2.5-coder-1.5b-q4_k_m \
  GROUNDWORK_TRACE=../.local/trace.jsonl make api
```

The [server-only configuration](backend/.env.template) also supports an explicitly authorized paid OpenAI endpoint with [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs). Paid requests require a separate opt-in, model and key. This path has no live validation here. Never put a secret in the browser or point an unauthenticated public API at billable inference.

For the evaluated 7B model on the prepared Mac, start the local server from the project root. Use the second command in a separate terminal in place of the keyless API. Do not run two model servers simultaneously.

```sh
.local/llm/llama-b13638/llama-server -m .local/llm/phase2/qwen2.5-coder-7b-instruct-q4_k_m.gguf -c 8192 -np 1 --host 127.0.0.1 --port 8089 -a qwen2.5-coder-7b-q4_k_m --no-ui --seed 872
GROUNDWORK_PROVIDER=local GROUNDWORK_SOLVER=structured GROUNDWORK_MODEL=qwen2.5-coder-7b-q4_k_m make api
```

## Historical development baseline

Out of 30 historical Python issues across five repositories, the first three files included an accepted edit location in **18 cases using lexical ranking**, 19 with graph expansion and 8 with keyword search. Five separate pilot issues preceded the comparison.

| Question | Evidence | Decision |
| --- | --- | --- |
| Does the graph help? | Two wins and one loss against lexical ranking. The paired 95% interval spans −6.7 to +16.7 percentage points. | Phase 1 selected lexical. Hybrid now defaults on for new analyses. |
| Is a matching quote enough? | All 90 lexical top-three quotes matched the archives. They showed only 25 of 205 original lines changed in the accepted patches. | Present the source as a lead. Report omissions and expose exact lines. |
| Can Git prove a fix? | In one replay, nine edits applied. Source review found defects in all nine, including a new two-function cycle. | Reject those classes of edit. Keep application separate from reproduction, regression and suite results. |
| How many issues are confirmed fixed? | Zero at the Phase 1 freeze. The later offline replay confirmed one historical draft. | Withhold claims about repair accuracy, cost per resolution and developer time saved. |

The final 1.5B development replay produced **12 applying drafts in 90 assignments**. Six touched an accepted file. Three changed an old line also edited by the accepted patch. These three assignments covered two issues. No correction produced an additional applying draft. The [downloadable example](frontend/evidence/mobile-replay.png) is one of those two issues.

See [per-issue results, latency, tokens, costs, failed drafts and uncertainty](docs/benchmark/README.md). Later runs on these same issues are development diagnostics. They cannot serve as fresh held-out results.

```sh
make evaluate
# With the matching local model already serving
GROUNDWORK_MODEL=qwen2.5-coder-1.5b-q4_k_m make evaluate-model
```

The first command verifies the manifest, acquires missing pinned public data and runs retrieval, reporting and a source audit. The second also generates edits and independently rechecks saved diffs against the archives. Results go in a new `.local/bench/run.*` each time. An incomplete assignment or candidate pending independent checks gives a nonzero exit. No upstream code runs. Keep evaluator data outside any solver tools.

## How it works

1. [Acquisition](backend/ingestor.py) validates GitHub URLs, public visibility, issue identity and a full commit. It checks the [tree](https://docs.github.com/en/rest/git/trees), file sizes and blob IDs. The sample is capped at 128 files, 256 KiB each for hybrid or 128 KiB for classic arms and 4 MiB total. Oversized files, excluded paths, parse failures and unresolved calls are visible limitations.
2. [Mapping](backend/cartographer.py) uses Python AST and Tree-sitter for JavaScript and TypeScript. [Retrieval](backend/retrieval.py) ranks paths and code using issue terms, symbols, test and traceback hints and optional static connections. Dynamic dispatch and incomplete imports limit the graph. JS and TS have source review only.
3. [Evidence checks](backend/evidence.py) bind each observation to a revision, file fingerprint, line range and literal quotation. A definition proves existence. Behaviour remains an inference. [Source questions](backend/pipeline.py) return ranked evidence. The downloadable Markdown describes the pre-draft analysis.
4. [Storage](backend/cache_manager.py) uses SQLite and independent random analysis IDs. Cache identity includes the exact issue, visibility, revision, language, ranker and implementation and model configuration. Metadata lookup failures stop the request. Explicit links restore stored analyses for up to 24 hours, subject to a 24-snapshot and 96-draft limit. Each compressed snapshot is capped at 8 MiB. Refresh creates a new ID and preserves explicit revision pins.
5. [Drafting](backend/contribution_drafter.py) sends an initial set of up to three numbered Python excerpts to the [model](backend/provider.py). Set `GROUNDWORK_SOLVER=structured` for the evaluated bounded multi-line and multi-file workflow. Without it the compatibility editor selects one replacement line. Both allow at most one correction. Local code validates the unique anchor, builds the diff and checks Git output against expected bytes in a temporary directory. Generated changes can still be wrong. No automatic submission, repository installation or test execution is available.
6. [OpenTelemetry](backend/telemetry.py) emits nested metadata spans. The optional JSONL export rotates at 4 MiB with two backups. It excludes prompts, source, keys and model reasoning. [Example trace](docs/benchmark/model-trace.jsonl) · [Instrumentation reference](https://opentelemetry.io/docs/languages/python/instrumentation/).

Read the [operation guide](docs/phase2/operations.md) for opt-in local OTLP, request limits and readiness. The [concurrency measurement](docs/phase2/load.md) covers local snapshot reads only. Use the [paired model instructions](docs/phase2/models/README.md) for the exact local settings.

## Verify and release

With both dependency sets installed, run `make check` from the root with ports 3191 and 3193 free. On macOS install Google Chrome. On Linux install the Playwright browser and its OS dependencies with `(cd frontend && npx playwright install --with-deps chromium)`. CI exercises synthetic failures and offline cases. The separate opt-in live test is `(cd frontend && node scripts/live-smoke.mjs)` with the local API and frontend running.

This branch is suitable for a local source-review demo. Public release requires an abuse-control and data-retention review. Automated live execution remains disabled. The [five-developer study](docs/phase2/usability.md) still needs independent volunteers. See the [change rationale, release checklist and rollback](docs/verification.md) and [Phase 2 changed ranges](docs/phase2/changed-lines.txt).
