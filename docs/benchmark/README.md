# Can a developer find the edit? — historical Phase 1 record

The results below are preserved at their original revisions. See the [Phase 2 results and current limits](../phase2/continuation/README.md) for the subsequent independent checks and the separate 30-pair comparison.

**The graph advantage is inconclusive.** In the held-out set, graph expansion found an accepted Python file in the first three results for 19 of 30 issues. Lexical ranking found one for 18. Keep lexical ranking as the default. Improving source sampling and locating the actual changed lines deserve priority.

## What the 30 cases show

| Retrieval arm | Pilot file hit | Held-out file hit | Top-three quotes matched | Pre-fix changed lines visible |
| --- | ---: | ---: | ---: | ---: |
| Keyword baseline | 2/5 | 8/30 | 90/90 | 0/205 |
| Groundwork with graph | 4/5 | 19/30 | 90/90 | 24/205 |
| Groundwork without graph | 4/5 | 18/30 | 90/90 | 25/205 |

The [early development pass](development.jsonl) scored 5/5 without graph using a different ranker build. The frozen [pilot](pilot.jsonl) and [locked run](locked.jsonl) use disjoint issues. All 90 locked rankings completed. Each used the same sampled sources for that issue. At least one accepted Python file entered the sample on 25/30 issues. The retrieval-only arms made zero model calls, consumed zero model tokens and incurred zero model fees. Each [pilot report](pilot.report.json) and [locked report](locked.report.json) records observed p50 and p95 seconds by arm, counts and missing values. These timings span selection, mapping and ranking of a local snapshot. Reading or downloading that snapshot is timed separately as `load_s`. The [trace](trace.jsonl) contains metadata from a real attempt. Git HEAD can predate uncommitted edits, so the [implementation hashes](locked.config.json) identify the measured files.

* A hit means at least one of the first three distinct paths appeared in an accepted Python change. Other plausible fixes may exist. The graph beat keyword on 11 issues, lost on 0 and tied on 19. The paired hit difference was +36.7 percentage points, with a 95% bootstrap interval of +20.0 to +53.3.
* Against the same ranker without graph expansion, the graph won 2, lost 1 and tied 27. The paired difference was +3.3 points, with an interval of −6.7 to +16.7. For each matched issue and repeat ID, calculate the difference, average within issue and resample issues with replacement 10,000 times using seed 20261222. Intervals use percentiles. One repeat per issue was assigned. Repository clustering and convenience sampling limit generalization.
* The [post-run evidence audit](locked.audit.json) replays each top three against independently read archive bytes. It checks path, commit, one-based range and literal quote. Precision here applies only to exact excerpts. For coverage, count unique deleted or replaced pre-fix Python lines visible in those excerpts across the accepted diffs. Pure insertions have no old lines and large changes have more weight. This exploratory measure explains how accurate citations can still miss the edit. Behavioural precision and coverage remain unscored without independent labels.
* All 35 accepted diffs and their evaluator test patches passed static Git checks separately and together on their corresponding pre-fix source. The regression suite was **never executed** here. A clean apply cannot establish a fix. The retrieval-only resolution, preservation and regression outcomes are unknown. The initial [draft pilot](model-pilot.report.json) used a separate model configuration and produced no patch in 15 arm assignments. Keep development and changed-prompt results separate.

### Three failures to inspect

1. [Requests #1723](https://github.com/psf/requests/issues/1723) had an accepted change in `requests/sessions.py`. The file was sampled. The graph put a test file, an adapter and vendored connection code ahead of it.
2. [Pylint #6471](https://github.com/pylint-dev/pylint/issues/6471) changed files under `pylint/lint/`. Neither target made the bounded sample. Reranking the same files cannot recover this miss.
3. [pytest #7126](https://github.com/pytest-dev/pytest/issues/7126) changed `src/_pytest/setuponly.py`. Lexical ranking placed it second. Graph expansion displaced it with other pytest internals. The graph can harm a diagnosis.

## Local model experiment

**There are no independently confirmed resolutions.** The model was Qwen2.5-Coder-0.5B-Instruct Q4_K_M. Use it to exercise the protocol on a laptop. A one-line replacement from a small model has limited relevance to broad issue repair. The model saw three eligible numbered Python excerpts at most, never the accepted fix or evaluator diff. A local script independently reopened the saved patch by digest and ran Git against the pre-fix archive. It checked that the target was in scope. This says nothing about how the edited code behaves.

The initial model [pilot](model-pilot.jsonl) failed to produce a single accepted edit. Asking the model to copy exact source was unreliable. A [numbered line pilot](line-pilot.jsonl) produced two applying patches but both copied an unrelated addition example from the prompt. We removed the example and rejected new unrecognized names. The [last development pilot](final-pilot.jsonl) then produced one applying patch across 15 assignments. These changed configurations remain separate from the locked comparison.

### Locked comparison at commit 7c980b2

| Arm | First applied | Applied after correction, total | Applied to an accepted path | No draft | p50 / p95 seconds | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Keyword, one call | 3/30 | 3/30 | 0/30 | 27/30 | 0.748 / 1.134 | 72,072 |
| Graph | 4/30 | 5/30 | 4/30 | 25/30 | 0.907 / 1.552 | 133,491 |
| Lexical | 4/30 | 5/30 | 4/30 | 25/30 | 0.852 / 1.744 | 134,207 |

[Records](model-locked.jsonl) · [Build fingerprints](model-locked.config.json) · [Report](model-locked.report.json) · [Git replay and failure counts](model-locked.git.json) · [Trace with a patch check](model-trace.jsonl)

All 90 assignments ran without infrastructure errors. Latency includes sampling, indexing, ranking, model requests, repair and the local edit check. It excludes downloading the dataset, model startup, external evaluation and UI time. The server was warm and the fixed arm order permits prefix reuse. Do not infer a causal speed difference. Token figures are reported by the server across all calls, including retries. There were no provider fees. Dollars per resolution is undefined. Unavailable reproduction, accepted-fix preflight, regression and preservation checks account for 90/90 unknowns on each metric. Of 90 assignments, 77 produced no patch and 13 await execution. The mechanically computable zero deltas on matched no-patch pairs omit every unexecuted candidate. No inference about paired issue resolution is possible.

### Post-review replay at f079cd6

In Pylint case 6386 a model replaced a dictionary mutation with a bare value. Git accepted it. We subsequently rejected bare literal, name and attribute statements, then repeated the pilot and all 30 cases. These are development results on previously seen tasks. The [pilot](review-pilot.jsonl), [raw attempts](review-locked.jsonl), [report](review-locked.report.json), [static replay](review-locked.git.json) and [configuration](review-locked.config.json) are separate from the locked data.

| Arm | First applied | Total applied | On an accepted path | Unknown resolutions | p50 / p95 seconds | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Keyword | 2/30 | 2/30 | 0/30 | 2/30 | 0.473 / 0.904 | 72,072 |
| Graph | 2/30 | 3/30 | 3/30 | 3/30 | 0.793 / 1.410 | 136,807 |
| Lexical | 3/30 | 4/30 | 3/30 | 4/30 | 0.882 / 1.497 | 135,889 |

The remaining 81 assignments produced no patch. Nine drafts passed Git and received the further review below. No generated repository code was run. The result supports a source-review workflow with optional experimental drafting.

### What happened to those nine drafts

An independent source review found three docstring-only changes, two new call cycles, two dropped returns and two lost assignments. For example, in xarray PR 4075 both Groundwork variants redirected a call in `_weighted_sum` to `_weighted_mean`, which already called `_weighted_sum`. Git had accepted both edits. After the review, an independent verifier replayed the nine saved edits through the stricter checks in fcec08e. All nine were rejected.

We ran a separate diagnostic on the exposed data with the same 0.5B model. The [pilot](guard-pilot.jsonl) and [30-case run](guard-locked.jsonl) produced zero applicable drafts across 15 and 90 assignments respectively. In the latter run all 150 proposals, including corrections, were rejected or abstained. The 90 assignments yielded zero resolutions because no candidate remained. All 90 reproduction, regression and suite outcomes remained unavailable. Total provider fees were $0. Cost per solve is undefined.

| Arm | Applied first / total | p50 / p95 seconds | Tokens |
| --- | ---: | ---: | ---: |
| Keyword | 0/30 and 0/30 | 0.453 / 0.820 | 72,072 |
| Graph | 0/30 and 0/30 | 0.883 / 1.349 | 141,080 |
| Lexical | 0/30 and 0/30 | 0.869 / 1.479 | 143,018 |

[Guard configuration](guard-locked.config.json) · [Report](guard-locked.report.json) · [Failure counts](guard-locked.git.json) · [Real correction trace](guard-trace.jsonl)

The [retrieval pilot replay](replay-pilot.jsonl) and [30-case replay](replay-locked.jsonl) matched the original source hashes and top-three paths on all 105 assignments. The quote audit was byte-identical. [Retrieval timing](replay-locked.report.json) includes no model requests.

### Larger model on the same exposed tasks

The following diagnostics use [Qwen2.5-Coder-1.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/tree/f86cb2c1fa58255f8052cc32aeede1b7482d4361). The weight file SHA-256 is `cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046`. We verified the download and used Python 3.11.18 and the same llama.cpp build, context, seed, prompt and budgets. Some checks changed between runs. The laptop also ran other tests during portions of the diagnostics. Compare outcomes within a configuration only.

**At b378839** the [pilot](larger-pilot.jsonl) produced two applying edits. One replaced an import group with an unrelated module. Another referenced an argument from a nested function outside its scope. Neither constitutes a credible fix. The [30-case diagnostic](larger-locked.jsonl) produced the following results.

| Arm | First applied | Total applied | Accepted path | Accepted old line | p50 / p95 seconds | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Keyword | 4/30 | 4/30 | 0/30 | 0/30 | 2.292 / 4.218 | 72,050 |
| Graph | 6/30 | 7/30 | 5/30 | 2/30 | 2.195 / 3.505 | 126,627 |
| Lexical | 5/30 | 5/30 | 3/30 | 1/30 | 1.597 / 3.507 | 129,834 |

[Configuration](larger-locked.config.json) · [Report](larger-locked.report.json) · [Independent Git checks](larger-locked.git.json) · [Later line audit](larger-locked.overlap.json)

The old-line audit asks whether an applying draft and the accepted diff replace or delete at least one identical pre-fix path and line. It misses insertion-only changes and alternative solutions. A hit can still be wrong. For [Requests issue 2316](https://github.com/psf/requests/issues/2316), two drafts changed the right line but used a generic string conversion where the accepted patch used a compatibility helper. For [pytest issue 6189](https://github.com/pytest-dev/pytest/issues/6189), the graph draft removed a string replacement and returned an earlier join result. That is a promising candidate for isolated testing. Neither result has runtime evidence.

A separate reviewer checked the 18 artifacts including the pilot. Replaying the [original model run](model-locked.overlap.json) and [first review run](review-locked.overlap.json) with the same audit found zero overlapping old lines in either set. The recheck reproduced every previous Git record when excluding the additional fields.

**At 2531ddd** the scope-aware validator rejected both pilot edits. Its [30-case replay](scope-locked.jsonl) produced 4, 6 and 4 applicable drafts in keyword, graph and lexical order. [Report](scope-locked.report.json) · [Line audit](scope-locked.git.json) · [Configuration](scope-locked.config.json). Two pytest drafts replaced the call that runs a test with an assignment to its teardown method. Static inspection showed the problem. We subsequently guarded dropped standalone calls and new direct dynamic execution references. Neither check can guarantee that an edit is safe.

### Release code at dfa4755

**No issue has an independently established fix.** The final [pilot](release-pilot.jsonl) produced no applicable edits across 15 assignments. The [30-case run](release-locked.jsonl) used 142 proposals across all 90 assignments. Twelve first proposals applied. No correction added an applying edit. Three assignments touched an old line changed in the reference patch, covering two distinct issues. Neither the pilot nor the 30 issues are fresh data after development.

| Arm | Top-three hit | Applied first / total | Accepted path | Accepted old line | No draft | Confirmed solves | Pending | p50 / p95 s | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Keyword | 8/30 | 4/30 and 4/30 | 0/30 | 0/30 | 26/30 | 0/30 | 4/30 | 0.761 / 1.956 | 72,050 |
| Graph | 19/30 | 5/30 and 5/30 | 4/30 | 2/30 | 25/30 | 0/30 | 5/30 | 1.433 / 2.507 | 128,970 |
| Lexical | 18/30 | 3/30 and 3/30 | 2/30 | 1/30 | 27/30 | 0/30 | 3/30 | 1.331 / 2.699 | 134,452 |

[Configuration](release-locked.config.json) · [Report and paired denominators](release-locked.report.json) · [Per-draft Git and line checks, rejection counts](release-locked.git.json) · [One real trace](release-trace.jsonl) · [Pilot checks](release-pilot.git.json)

All 90 rankings completed, with zero provider outages. Local model fees were $0 across 335,472 tokens. Cost per successful resolution is undefined. For each arm all 30 preflight, regression and existing-suite outcomes remain unknown. The 78 no-patch outcomes cannot solve a task. The 12 applying attempts need runner evidence. The paired resolution intervals in the machine report describe only matched known failures. They give no estimate of the difference on unexecuted patches. The report intentionally exits 2 while checks are outstanding.

The [recheck command](../../backend/bench/recheck.py) with `--lines` calculates the additional overlap fields after all model calls for a split. It reopens hashed diffs, validates target scope and runs Git on pristine archive bytes. The separate signed-result report leaves candidate application pending until a trusted runner independently confirms it. A static Git success never sets the signed test outcomes.

### Exact inference setup

The original 0.5B model runs used Python 3.12.16, macOS ARM64, 16 GB RAM, [llama.cpp b13638](https://github.com/ggml-org/llama.cpp/releases/tag/b13638) and [Qwen weights](https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/tree/ebb2015119c907b064c512bf053e945850b5875f). The macOS ARM64 archive SHA-256 was `39eb218b6bc096a6697427407d19c45969eb9e2f7eb4e1d1bb767f7807746c0a`. The GGUF SHA-256 was `1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32`. Generation used temperature zero and up to 128 output tokens per call for numbered edits, 384 in the original copy pilot. No guarantee of identical decoding on other hardware. Start a trusted local model in a separate terminal.

```sh
llama-server -m qwen2.5-coder-0.5b-instruct-q4_k_m.gguf -c 8192 -np 1 --host 127.0.0.1 --port 8089 -a qwen2.5-coder-0.5b-q4_k_m --no-webui --seed 872
```

For the 1.5B diagnostics and release code, use the alternative command below with the separately pinned weight file. Run only one server.

```sh
llama-server -m qwen2.5-coder-1.5b-instruct-q4_k_m.gguf -c 8192 -np 1 --host 127.0.0.1 --port 8089 -a qwen2.5-coder-1.5b-q4_k_m --no-ui --seed 872
```

This loopback server has no authentication. Stop it after use. The local solver saves exact diffs only under ignored `.local/bench/drafts`. They may include third-party code. These benchmark records contain hashes and no patch content. The separate [licensed UI replay](../../frontend/src/recording.json) includes one public pytest diff from the live API run. Run `python -m bench.recheck locked ../.local/bench/solver-locked.jsonl` after generation to verify your saved diffs without running project code. A different model run can yield different hashes.

## What was frozen

The source is [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a), split `test`. [Selection](selection.json) stores pairs of **pull request number, issue number**. Dataset instance IDs identify PRs. We checked references on the PR pages and matched titles on actual issue pages before running retrieval. [Manifest](manifest.json) records both URLs, the base SHA, version, environment setup SHA, test group sizes and SHA-256 fingerprints of the frozen statement, reference diff, test patch and test IDs. Re-reading the pinned Parquet resolves the text and tests without redistributing third-party code, issue bodies or excerpts. No blanket redistribution permission is assumed. Public tasks could appear in model training data. The dataset statement may contain later edits to the original issue. We cannot independently reconstruct every edit timestamp.

We chose five relatively compact Python projects with enough tasks to run locally. Sort PRs numerically within each project, then interleave projects in selection-file order. Require nonempty failing and preservation groups, a test patch, a bug report and a single confirmed issue. Use the first eligible case per project as the pilot. Continue to 30 additional cases, advancing to the next eligible project when a pool runs out. Five projects, 35 distinct issues and no retrieval outcome used for selection. The locked counts are Requests 6, xarray 7, Pylint 5, pytest 6 and Sphinx 6. This is a deliberately bounded sample of a public benchmark.

| Excluded PRs reviewed before the cutoff | Reason |
| --- | --- |
| pylint 4551, 4604, 4661 | Empty preservation group |
| requests 1766, pytest 5809 | The linked number redirects to a PR |
| pylint 8898, pytest 5840 | Successor or multiple references without a single confirmed issue |
| xarray 3993, sphinx 7748 | API enhancement or feature request |

The three arms share the sampler and pre-fix bytes. The keyword arm ranks by basic term matches and allows one model proposal. Groundwork uses lexical path and symbol signals plus an edge propagation step. The ablation removes that step. Each Groundwork variant permits one bounded correction. Compare first attempts separately. All use eight ranked candidates at most, the same provider and prompt per configuration, and 120 seconds per assignment. The correction budget differs from the one-shot arm by design. Rankers and models receive only the frozen issue statement and bounded pre-fix sources. Existing repository tests can be sampled. The reference patch, evaluator tests, later comments and hints stay outside model input. Never give the solver a filesystem tool against the evaluator cache.

## Reproduce

Run from the repository root with Python 3.12 and Git. Use a new output path for each run. The first run fetches pinned public inputs under ignored `.local/bench/`. Use `--offline` on subsequent retrieval, audit and report commands when those inputs are present.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt -r backend/bench/requirements.txt
cd backend
python -B -m pytest -q tests/test_benchmark.py
python -m bench.corpus
export PYTHONHASHSEED=0
export GROUNDWORK_TRACE=../.local/bench/replay-trace.jsonl
python -m bench.run pilot ../.local/bench/replay-pilot.jsonl
python -m bench.report pilot ../.local/bench/replay-pilot.jsonl
python -m bench.run locked ../.local/bench/replay-locked.jsonl
python -m bench.report locked ../.local/bench/replay-locked.jsonl
python -m bench.audit locked ../.local/bench/replay-locked.jsonl
```

With a trusted local OpenAI-compatible structured-output server already listening at `127.0.0.1:8089`, set its exact model name and run generation separately. The benchmark rejects remote providers. The model identifier and code hashes are written beside the attempts. Pin the actual model weights and inference configuration externally. Never merge different configurations or splits.

```sh
export GROUNDWORK_PROVIDER=local
export GROUNDWORK_MODEL=qwen2.5-coder-0.5b-q4_k_m
python -m bench.run pilot ../.local/bench/solver-pilot.jsonl --generate
python -m bench.report pilot ../.local/bench/solver-pilot.jsonl
python -m bench.run locked ../.local/bench/solver-locked.jsonl --generate
python -m bench.report locked ../.local/bench/solver-locked.jsonl
```

The report exits 2 for missing assignments, infrastructure failures or drafts awaiting independent checks. A provider failure preserves a completed ranking. Missing outcomes are excluded from paired comparisons and retained in the assignment totals. Timing uses nearest rank. USD per solve requires complete billing, known outcomes and at least one independently confirmed success. Local model billing is zero and excludes compute, hardware and energy. Invalid records fail validation. The legacy `bench.paired` accepts caller-supplied flags and is restricted to smoke tests.

## Independent execution gate

Execution is disabled. No trusted runner, approved image digests, or attestation key were supplied. Environment setup commits in the manifest are historical inputs, **not runnable image digests**. There is no fallback to the host. A trusted external operator must independently build, review and pin a disposable environment for each case, with unprivileged execution, no host mounts, credentials, network or privileged sockets, and enforced CPU, memory, process, output and wall-time limits. Keep the signing service outside that environment. Use fixed test commands in the reviewed runner. Keep the candidate patch separate from evaluator tests.

The [verifier](../../backend/bench/adjudicate.py) accepts an operator policy with `config` (run configuration digest), `runner` (64 lowercase hex digits), `images` (case to `sha256:…` mapping) and `public_key` (raw Ed25519 verification key as hex). Supply this trusted policy independently of the solver and artifacts. The external signer must validate the candidate bytes against the bound digest and preserve the runner logs independently.

Each evidence file is named `<digest(binding)>.json`. The binding covers config, case, SHA, arm, repeat, source sample, task digest, zero-based attempt, patch digest, checker version, runner and image. The JSON envelope contains `payload` and a hex `signature` over the raw 32 bytes of the SHA-256 digest of canonical payload JSON. See [canonicalization](../../backend/bench/corpus.py) and the [signed fixture](../../backend/tests/test_benchmark.py). The payload contains the binding, applied boolean, check seconds and three maps named `before`, `accepted` and `after`. Keys are SHA-256 hex digests of UTF-8 test IDs. Values are `passed` or `failed`. On failed application, `after` is null. Exact test sets, expected baseline failures, clean accepted fix, application, fixed regression and preservation of every named existing test are required for success. The measured suite covers the manifest's test groups only.

```sh
python -m bench.report locked ../.local/bench/solver-locked.jsonl --policy "$TRUSTED_POLICY" --evidence "$SIGNED_RESULTS"
```

The signature integration test uses a fresh test key and synthetic results. It measures verifier correctness only. [Independent developer review](reviewers.md) is pending.
