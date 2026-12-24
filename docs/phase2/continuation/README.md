# Completing the paired drafting comparison

## Protocol and interpretation

The original [five pairs](../models/README.md) were already observed. This is a continuation on positions 6–30 of the same [held-out manifest](../heldout.json) under the original [acceptance criteria](../solver.md). The retrieval outcomes had already been inspected. This extension cannot provide a new blind test or establish generalization. No development cases, repeat runs or replacements enter the 30-pair aggregate.

[The selector](run.py#L13-L37) rejects differences between the previous configuration and the current implementation on positions 1–5. It verifies both earlier model records before selecting the disjoint remainder in manifest order. The [new config](data/solver.config.json) differs only in case IDs and task digest. Its canonical SHA-256 is `57aadc4e33d9701c5755e4f9c3bfc08b18e4b48d50fca7075c742e8197fde4f5`. We did not re-run the first five, change the prompt, tune on held-out results or run repository tests during inference.

The [launcher](run.sh) uses the same model order, llama.cpp server, Q4_K_M weights, context, seed, temperature and model budgets as [the first batch](../models/run.sh). Both models received improved samples and hybrid retrieval. Only previously cached inputs were used. The local trace export includes task IDs, public revision identifiers, timings, token usage, model metadata and relationships between spans. The offline report checks allowed keys, span parentage and per-task outcomes. Raw prompts, source excerpts and generated patches are absent from these trace files. Model servers ran one at a time. Other development work shared the Mac, so measured latencies and memory are descriptive.

A parsed edit can still fail checks and produce no diff. An applicable diff passed static checks and Git application. The solver's `pending` status records that application. Functional outcomes require separate independent evidence. Cases with no eligible Python source count as zero-call outcomes and remain in the denominator. Explicit abstentions and cases without an eligible source are distinct.

## Reproduction

Run the combined evidence check from the repository root with Python 3.11. It reads only versioned files. Both commands should exit zero with no diff. The second additionally needs the local offline source cache and private draft files.

```sh
.venv/bin/python -IB docs/phase2/continuation/report.py | diff -u docs/phase2/continuation/results.json -
.venv/bin/python -IB docs/phase2/continuation/recheck.py | diff -u docs/phase2/continuation/rechecked.json -
```

To repeat only positions 6–30 on macOS with matching cached inputs and both pinned weights, leave port 8089 free and provide a new absolute output path. This command launches the local model servers and takes several minutes.

```sh
bash docs/phase2/continuation/run.sh "$PWD/.local/remaining-pairs"
```

Unix seconds, server RSS in KiB and the free percentage from `memory_pressure -Q` were sampled about once per second. RSS can omit unified memory used by Metal. Samples can miss peaks. Per-case latency includes offline preparation and solver checks. Model startup and weight hashing are excluded. The median averages the two middle observations. The 95th percentile uses nearest rank. Local inference incurred no API charges. Hardware and electricity costs were not estimated.

## Combined results

[Generation records](results.json) count all 30 assignments per model, including one zero-call issue per model. [Application rechecks](rechecked.json) cover 14 continuation drafts. [Independent decisions](outcomes.json) reconcile both cohorts with [the evaluator](../runtime.md). Model records retain their original pending state. The later VM outcome is a separate observation.

| Measure | 1.5B | 7B |
|---|---:|---:|
| Assigned / received a model call | 30 / 29 | 30 / 29 |
| Model calls | 55 | 44 |
| Issues with parsed edit proposals | 28 | 28 |
| Applicable first / final drafts | 2 / 3 | 13 / 13 |
| Applicable in first five / next 25 | 0 / 3 | 2 / 11 |
| Verified in first five / next 25 | 0 / 0 | 1 / 1 |
| Confirmed / assigned | 0/30 | 2/30 |
| Failed regression / outcome unknown | 1 / 2 | 4 / 7 |
| Existing tests preserved among fully judged | 1/1 | 6/6 |
| Explicit abstentions / generation infrastructure errors | 0 / 0 | 0 / 0 |
| Repeated action / rejected edit / truncation at stop | 18 / 7 / 1 | 13 / 2 / 1 |
| Input / output tokens | 95,890 / 6,744 | 77,191 / 6,454 |
| Total / mean tokens per assignment | 102,634 / 3,421 | 83,645 / 2,788 |
| Provider call median / p95 seconds | 1.60 / 3.76 | 8.05 / 13.24 |
| Issue median / p95 seconds | 3.74 / 6.96 | 12.42 / 23.30 |
| Total measured issue seconds | 123.86 | 408.50 |
| Highest sampled server RSS, MiB | 2,659.9 | 4,962.8 |
| Minimum reported system free percentage | 49% | 20% |
| API fees per assignment | $0 | $0 |

The paired application difference was 11 wins, one loss and 18 ties for 7B, or +33.3 percentage points. The seeded case bootstrap in [bench/report.py](../../../backend/bench/report.py#L230-L265) gives +13.3 to +53.3 points at 95%. The outcome is Git applicability. Nine incomplete runtime judgments prevent a comparable inference about repair quality. Only two issues reached confirmed resolution on this cohort, below the five-issue aspiration. API dollars per confirmed resolution are zero on 7B and undefined on 1.5B.

The smaller model's one extra applicable draft after correction was Sphinx 8269. The disconnected environment also broke the reference control. The larger model's additional calls added no applicable draft. The models never explicitly abstained. They often repeated a rejected edit instead. A model refusal, a case without eligible source, an invalid edit and a repeated action are separate failure states. Online feedback from hidden tests was never used during these runs.

The comparison deliberately excludes later application changes to source windows and draft review. Both original model files were hashed again at final recovery. Their SHA-256 values match the two solver configs. The code, case groups and outputs are preserved so a later run can be compared without changing this record.
