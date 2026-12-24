# Follow-up on Python source windows

## Acceptance criteria

A maintainer needs editable lines in the first three quotations. Keep hybrid file order,
the 40-line and 6,000-character limits per excerpt, and the frozen results. Before
changing selection, independently reconstruct both cohorts' old-line labels from
matching diff text and pre-fix snapshots, verify function ownership and reproduce
the stored hybrid counts. Separate insertion-only issues, non-function edits,
function midpoint hits and visible changed lines. Use only development examples
to design and compare a candidate. Check scope boundaries, ambiguous names,
tracebacks, exact citations and unchanged fallbacks. Report regressions as well as
gains, without implying a repair or blind result.

## Results

**The frozen counts reproduce, but some patch coordinates are stale.** The independent
reader in `backend/bench/localize.py:20–117` checks the original side of each Python
hunk, including unchanged context. If a header points to different text, the diagnostic
accepts only a unique full match in that file. One development hunk moved nine lines
forward without changing aggregate scores. In one held-out issue, 21 hunks moved
four lines back. All stored locations, manifests and frozen scores remain unchanged.

| 30 issues per row | Function midpoints | Functions touched | Changed lines visible | Issues with a visible change | Context lines |
|---|---:|---:|---:|---:|---:|
| Held-out frozen | 3/52 | 7/52 | 12/113 | 5/21 | 2,386 |
| Held-out aligned diagnostic | 3/49 | 7/49 | 8/113 | 5/21 | 2,386 |
| Development frozen and aligned | 14/45 | 15/45 | 43/205 | 13/25 | 2,551 |
| Development refined, aligned | 14/45 | 15/45 | 44/205 | 14/25 | 2,526 |

The frozen function metric credits the innermost function containing the midpoint
of a top-three quotation. A touched function owns at least one quoted line.
Both include nested definitions, methods and async functions, using the def line
through the AST end line. Decorators precede their definition and can belong to
an outer scope. These conventions exclude lambdas as independent targets.
Five development and nine held-out cases have no deleted or replaced Python
line. Pure insertions cannot be assessed this way. Eight aligned held-out old
lines fall outside functions, including possible class or module edits.

The aligned held-out targets include 40 functions in the first three files,
but only seven overlap a quotation. A single excerpt per file often leaves
other definitions unseen. File ranking alone cannot fix this. Three of 20
eligible held-out issues had a function midpoint match. Changing the metric
to overlap would still leave 42 of 49 functions unseen.

## Narrow development change

In development case `pydata__xarray-4094`, the window at 1882–1921 included
the definition and documentation of `to_unstacked_dataset`, missing line 1964.
The revised window at 1953–1967 includes that operation. In
`backend/localize.py:11–73`, a unique indexed Python function whose initial
excerpt ends before its first statement after the docstring can move to
its body. The excerpt loses its definition label since the signature is no
longer visible. Traceback windows retain their original anchor. Stale sources,
ambiguous symbols, oversized first lines and parse failures keep the baseline.
This can lose useful signature or documentation evidence. A traceback may
itself refer to a different revision, and a cited frame need not be the cause.

Only one development top-three result changed. No top-three line or midpoint
hits regressed. All 90 candidate quotations passed local evidence checks.
Refining up to eight windows per issue added 53.6 ms total on this run.
The replay used no inference or paid services. The change has no demonstrated
function-hit or repair-rate improvement. Both existing cohorts were previously
inspected. No untouched evaluation is claimed.

## Reproduce

From `backend` with benchmark dependencies and pinned snapshots already cached,
run the following. The audit checks both archives. Candidate selection and replay
run on development only, with no target code executed.

```sh
python -B -m bench.localize
# development hunks by offset {9: 1}
# heldout hunks by offset {-4: 21}
# pydata__xarray-4094 {'lines_visible': 1, 'context_lines': -25}
python -B -m pytest tests/test_localize.py -q
# 5 passed
python -m ruff check localize.py bench/localize.py tests/test_localize.py
# All checks passed!
```
