# Issue localisation study

## Acceptance criteria written before implementation

A developer confronting an unfamiliar public Python issue needs the right pre-fix lines within a small context. The simplest baseline is keyword ranking on the original sample.

1. Replay the 30 development cases against the archived top-three paths, sample digests and changed-line totals for all three existing arms. Keep the five pilots and all historical records separate.
2. Pin a disjoint set of at least 30 issues before evaluation. Confirm the issue title and PR reference, base SHA, independent test groups, static patch applicability and snapshot digests. Reject overlap, malformed tasks and modified inputs. Supply only the frozen issue text and sampled base sources to the solver. Never execute a target repository on the host.
3. Keep sampling deterministic, path-safe and bounded by 128 files and 4 MiB. Preserve the historical selector and ranking modes. Unit test large files, path hints, symbol choice, traceback windows, stale content and exact quotations.
4. Select the new method on development cases only. Lock its code and budget before measuring the fresh cases. Compare the original arms, sampling alone and the combined method with paired observations. Preserve failure records.
5. Report file hits at 1, 3 and 5, reciprocal rank, function, changed-line, precision, coverage, context size, latency, memory, uncertainty and limitations. Keep runtime outcomes separate from retrieval. The aspirational thresholds are 80% hits at three and 95% sampling. Missing either calls for diagnosis, never changing the frozen cohort.

## Reconciliation

From backend, `python -B -m bench.phase2_audit` checked 210 rows per split. The [development](retrieval-development.report.json) and [held-out](retrieval-heldout.report.json) reports include seven arms and paired intervals. Hybrid found an accepted file at rank one in 22/30, by rank three in 24/30 and by rank five in 25/30. MRR at eight was 0.774. Sampling reached 28/30. The first three windows contained 2,386 lines. Median retrieval time was 552 ms and p95 924 ms. The full measurement process peaked at 198.19 MiB. The character counts describe context size. No model ran in this retrieval comparison.

The [function audit](localization.md) recovers the frozen 3/52 midpoint hits and 12/113 changed lines and identifies stale coordinates. Aligned counts are 3/49 and 8/113. Forty of the 49 functions were in top-three files. The main loss occurs within files. The new live refinement affects definition windows consumed by docstrings and changed only one top-three development excerpt. Re-evaluate on untouched data before claiming generalization.
