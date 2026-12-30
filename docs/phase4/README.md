# How far does a correct file recommendation take a contributor?

A contributor opens a bug in an unfamiliar Python project. Which three files should they read first? Groundwork's local hybrid ranker included a file from the accepted fix on **93 of 108 tasks (86.1%)**. The strongest comparator, Groundwork's lexical ranker, did so on **85 (78.7%)**.

Opening the right file still leaves work. Among 89 tasks where a fix removed or replaced existing Python lines, the top three files included a target on **77** tasks. Their displayed excerpts showed at least one changed line on **41**. A contributor following just those excerpts would miss all changed lines in 36 cases where a relevant file was in reach.

[Protocol frozen before ranking](https://github.com/devyansh7887/groundwork/blob/7201f3a072a3a5afb5c2ceb04d28d0ebfc38b011/docs/phase4/protocol.md) · [Task manifest](manifest.json) · [Predictions](run/predictions.jsonl) · [Reference paths](run/targets.json) · [Scores](run/summary.json)

[Read the separate field example of a merged JudgeSense contribution](#judgesense-from-issue-to-merged-patch).

## What we tested

The primary experiment measures file discovery in the **local Python workbench**. The [public app](https://thegroundwork.vercel.app/) has separate browser rules and a smaller file budget. Neither model generation nor user completion was measured in the 108-task run.

1. The [selector](../../backend/bench/freeze4.py) took a fixed number of distinct SWE-bench Verified problem statements per repository in hashed ID order. These four projects had no prior tasks in the tracked evaluations or local case archives. The dataset was already available and its metadata had been enumerated. “Unseen” means new to this evaluation history. Public tasks may occur in training data.
2. The [replay](../../backend/bench/replay4.py) read pre-fix Git blobs without executing target code. Each query used up to 16,000 characters of the problem statement, retaining any embedded hints. The dataset loader materializes other columns including patches. The ranking function receives only source and query. The [scorer](../../backend/bench/score4.py) joins reference paths after predictions have been written.
3. The [sampler](../../backend/ingestor.py) prioritizes path and title matches and limits candidates to 128 files, 256 KiB per file and 4 MiB total. The [hybrid ranker](../../backend/retrieval.py) weights issue terms, stack traces, filenames and code symbols and discounts auxiliary files. Lexical shares the index. These two methods indexed fewer files than the sample on 28 tasks. The two sampled sparse methods scored the entire sample using path and content. Full BM25 used the larger set of eligible decodable Python files up to 2 MiB each.
4. A hit requires any exact Python path from the reference implementation patch among the first *k* files. Every task stays in the denominator. A multi-file repair needs only one match. Alternative valid fixes could touch other files. MRR@8 averages the reciprocal of the first matching rank with zero beyond rank eight.

## Results on the locked cohort

![Top-three file hits across five methods](retrieval.svg)

| Method | Top 1 | Top 3 | Top 5 | MRR@8 | Median / p95 ms | Hybrid wins / losses at 3 | Hybrid advantage in points, 95% interval |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hybrid | 74 | **93** | 97 | .776 | 515 / 733 | — | — |
| Lexical | 64 | 85 | 91 | .697 | 511 / 718 | 9 / 1 | +7.4 [1.9, 13.0] |
| TF-IDF cosine | 44 | 77 | 87 | .576 | 16 / 22 | 18 / 2 | +14.8 [7.4, 22.2] |
| BM25 sampled | 43 | 70 | 76 | .526 | 41 / 65 | 25 / 2 | +21.3 [13.0, 29.6] |
| BM25 full | 38 | 61 | 74 | .481 | 70 / 225 | 35 / 3 | +29.6 [19.4, 39.8] |

A win means only hybrid hit on the same task. Against lexical, the other 98 tasks were ties. The paired percentile intervals use 10,000 task resamples with seed 2404. They are exploratory. Tasks cluster within four hand-chosen repositories and intervals have no multiple-comparison adjustment. We cannot infer the same gain across arbitrary projects.

| Top-three hits | Tasks | Hybrid | Lexical | TF-IDF | BM25 sampled | BM25 full |
|---|---:|---:|---:|---:|---:|---:|
| Django | 30 | 25 | 22 | 23 | 21 | 19 |
| Astropy | 20 | 19 | 17 | 15 | 12 | 12 |
| Matplotlib | 29 | 21 | 20 | 14 | 15 | 12 |
| scikit-learn | 29 | 28 | 26 | 25 | 22 | 18 |

**Cost of retrieval.** On an Apple M5 with 16 GiB shared memory, macOS arm64 and Python 3.11.18, the combined loop took [99.36 seconds wall time and 94.42 seconds of Python CPU](run/usage.json). Peak Python process RSS was 433.73 MiB, including imports and data loading, excluding child Git processes. No inference calls were made. Each method's latency includes its share of sampling and indexing charged in full, excluding Git reads, downloads and grading. Methods ran in fixed order with a shared 4,500-entry token-count cache. TF-IDF followed sampled BM25 with warm counts. These are observed timings under reuse. A cold-start speed comparison needs separate processes.

All 540 rankings completed. A second replay from cached Git objects reproduced every ranking, candidate sample and label, excluding timing fields. The initial protocol commit failed a lint check on dictionary construction. The [replay revision](https://github.com/devyansh7887/groundwork/commit/5f2eef9f7325e6a96062b9f33c6ef4e2993b0d87) fixed that before ranking. The manifest and endpoint stayed fixed.

## Where the contributor loses the trail

The sample contained a target on 104 tasks. Four misses happened before ranking and another eleven occurred after sampling. Eight of the fifteen misses were in Matplotlib. For example, on `matplotlib__matplotlib-26113` the first three results were `pyplot.py`, `figure.py` and `axes/_base.py`. The patch edited `axes/_axes.py`. A public API can look more relevant than the implementation behind it. Following a call from the wrapper is a hypothesis for a new experiment.

Two **post hoc** checks explain the limits of the headline number.

- **Hints in the report.** A case-insensitive substring search found a changed basename in 39 statements, including potentially ambiguous names. Hybrid hit on 38/39 of those and 55/69 of the rest. Naming a file may correlate with other ways a report is easier.
- **Lines visible.** The [audit](../../backend/bench/windows4.py) checked that the rankings matched the saved predictions, aligned old hunk context to the Git blobs and compared exact path and line pairs with the first three excerpts. It counted each deleted or replaced Python line once per task. All hunks aligned. The excerpts covered [99 of 464 lines (21.3%)](run/windows.jsonl). Large patches weigh more in this fraction. The 41/89 task result above gives each eligible task equal weight. Nineteen tasks had no old changed Python lines. An insertion can still have a useful location. Neither measure establishes a diagnosis.

**Design decision.** Keep the top-three list as a navigation aid. Before expanding the file list, test showing a second function within a likely file. Going from three to five files recovered only four additional tasks here. A future comparison should fix the total displayed lines, use fresh tasks and measure time to a failing regression.

## How far did local models get?

A separate **historical** 30-task experiment gave each local Qwen2.5-Coder model up to two calls. The table combines its original timings with the [follow-up VM verdicts](verification.md). The models were not run again. A verified patch had to pass all selected regression and preservation tests after the original reproduced the bug and the reference passed.

| Model | Applied | Verified / assigned | Failed | Unknown | Call median / p95 | Issue median / p95 | Sampled server RSS max | API fees |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.5B | 3 | 0/30 | 2 | 1 | 1.60 / 3.76 s | 3.74 / 6.96 s | 2,660 MiB | $0 |
| 7B | 13 | 2/30 | 6 | 5 | 8.05 / 13.24 s | 12.42 / 23.30 s | 4,963 MiB | $0 |

Forty-four assignments produced no applicable patch. Fixing missing dependencies and fixture setup resolved three of nine unknown verdicts, all as failures. Expanding ambiguous test IDs revealed two more failures in a sensitivity check. Those remain unknown under the original test identities. The other four lack complete evidence due to collection, teardown, network or malformed test-list problems.

The 7B model produced ten more applicable patches at about 3.3 times the median issue latency. Issue times include preparation and static checks and exclude startup and VM testing. RSS samples can miss peaks and GPU allocations. Electricity and hardware costs were unmeasured. [Resource details and agent evidence](agents.md) include tokens and limitations.

On those same 30 IDs, published mini-SWE-agent with Qwen2.5-Coder 32B, OpenHands with Qwen3-Coder 30B-A3B and SWE-agent with Claude Sonnet 4 reported 2, 15 and 23 resolutions respectively. Their [pinned submissions](agents.md#published-coding-agent-baselines) also cover the 108 new IDs. These are retrospective comparisons. Different prompts, tools, compute budgets and test harnesses prevent a controlled repair comparison.

## JudgeSense from issue to merged patch

Groundwork’s author used the public app with an AI coding assistant while working on [JudgeSense #89](https://github.com/rohithreddybc/judgeSense/issues/89). A spreadsheet could add spaces around a prediction ID. The scorer checked whether the trimmed ID was empty, then searched the benchmark with the original string. It counted a valid prediction as unknown and skipped it. If a later row contained the same ID without spaces, that row could determine the score.

### What the browser showed

The report already named `scripts/judgesense_score.py`. Groundwork ranked it first and displayed [lines 197–224](https://github.com/rohithreddybc/judgeSense/blob/6698f10dfea4752050838b50093f3f7acc6fe237/scripts/judgesense_score.py#L197-L224) near the command-line entry point. The contributor needed to look beyond that excerpt. The bug was in [the scoring loop at lines 114–126](https://github.com/rohithreddybc/judgeSense/blob/92d1e1ddf4a7cc86908fdbcd65e4250e5c2ffb0a/scripts/judgesense_score.py#L114-L126).

The contributor used an AI coding assistant to trace the lookup, prepare the Python change and write the test. The [fix](https://github.com/rohithreddybc/judgeSense/commit/9b0b816b4918a8b720875f398e4a5aa32d18be41) trims the ID once. Blank or absent IDs still count as missing. Lookup and duplicate detection use the same key.

### Why the test uses conflicting predictions

The [regression](https://github.com/rohithreddybc/judgeSense/blob/9b0b816b4918a8b720875f398e4a5aa32d18be41/tests/test_scorer_duplicates.py#L71-L87) gives the padded ID two agreeing decisions and the unpadded duplicate two conflicting decisions. A third ID contains only spaces. Both the buggy and corrected versions can score exactly one row. Checking the row count alone would miss the bug. Checking the score as well shows which prediction survived.

| Evidence | Result | What it establishes |
|---|---|---|
| Browser walkthrough at `6698f10d` | In an automated walkthrough, Groundwork imported local helper reports with JUnit results for the same 14 tests, from 13 passing to 14 passing. | The app displayed the changed outcome on the earlier checkout. |
| Submitted [commit](https://github.com/rohithreddybc/judgeSense/commit/215acf665d6dc76934fd66b2e3a6f344c0aa9cfd) based on `92d1e1d` | The regression failed on the original scorer. The contributor reran the tests locally. All 14 focused tests passed. | The submitted change reproduced the fix on the newer base. |
| [Upstream CI](https://github.com/rohithreddybc/judgeSense/actions/runs/52729313980) | All four jobs passed. The [unit test job](https://github.com/rohithreddybc/judgeSense/actions/runs/52729313980/job/163195522350) recorded 775 passes and 9 skips using the four [documented exclusions](https://github.com/rohithreddybc/judgeSense/blob/92d1e1ddf4a7cc86908fdbcd65e4250e5c2ffb0a/CONTRIBUTING.md#change-the-code-or-the-docs). | GitHub independently ran the contributor suite, two data audits and a counts check. |
| [PR #94](https://github.com/rohithreddybc/judgeSense/pull/94) | The maintainer merged the patch into `main`, closed #89 and [credited the contributor](https://github.com/rohithreddybc/judgeSense/blob/0dd2f8135e2725c25e8e8ad7b35f85ce859c3dfd/community/CONTRIBUTORS.md#L11). | The [maintainer’s feedback](https://github.com/rohithreddybc/judgeSense/pull/94#issuecomment-8217777567) specifically highlighted the conflicting duplicate test. |

**Limits.** This is one assisted contribution by Groundwork’s author. The assistant prepared the code and PR description. The author submitted the PR through GitHub, where the maintainer decided to merge it. The browser observations come from a local walkthrough. The PR, code and CI are public. This example is outside the 108 retrieval tasks and 60 model assignments. It cannot establish how often a beginner working alone would finish, or how much time the app saves.

**What to measure next.** Can a new contributor follow the command-line entry point to the scoring function, write a failing test and prepare a correct patch without coaching? The [human pilot plan](../phase3/validation.md#measuring-beginner-outcomes) compares GitHub alone with Groundwork. The [automated workflow test](../../frontend/portfolio-tests/contribution.spec.ts) exercises real local Git and Python with simulated GitHub responses.

### An earlier walkthrough stopped before submission

For [JudgeSense #18](https://github.com/rohithreddybc/judgeSense/issues/18), Groundwork also showed a caller instead of the [parsing loop](https://github.com/rohithreddybc/judgeSense/blob/e67f5df6b0648e0501384a44eb2e12c47ea88926/scripts/judgesense_score.py#L85-L89). A local regression for malformed JSON went from four of five tests passing to five of five. Another contributor resolved that issue in [PR #46](https://github.com/rohithreddybc/judgeSense/pull/46). Our local patch stayed unsubmitted.

## Reproduce the evidence

Use macOS or Linux with Git and the [Python 3.11 environment](../../README.md#run-locally). Install both backend and benchmark requirements before verifying the tracked results offline. The tests check the manifest digest, scores, line totals, figure, agent labels and VM decisions.

```sh
cd backend
python -B -m pytest -q tests/test_phase4.py tests/test_recover.py
python -B -m bench.score4
```

For a fresh retrieval replay, continue from `backend` with an unused output directory. The first command downloads the pinned dataset and shallow Git objects. No target code is installed or executed. Timing values will vary. Compare rankings and targets, then regenerate the exploratory windows against the published predictions.

```sh
PYTHONHASHSEED=0 python -B -m bench.replay4 ../.local/reproduction --fetch
python -B -m bench.score4 ../.local/reproduction --from-dataset --write
diff ../docs/phase4/run/targets.json ../.local/reproduction/targets.json
python - <<'PYTHON'
import json
from pathlib import Path

def records(folder):
    with (Path(folder) / "predictions.jsonl").open() as rows:
        return [{k: v for k, v in json.loads(row).items() if k != "ms"} for row in rows]

assert records("../docs/phase4/run") == records("../.local/reproduction")
PYTHON
PYTHONHASHSEED=0 python -B -m bench.windows4 | diff -u ../docs/phase4/run/windows.jsonl -
```

The [agent verification commands](agents.md#reproduce) can fetch and hash the original public result files. Replaying the [functional checks](verification.md#reproduce) additionally requires the original private drafts and VM environment. The public verification records support checking the classification logic without those private inputs.
