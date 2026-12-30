# Following up on the nine unknown outcomes

This is a post hoc replay of existing, digest-pinned Phase 2 drafts. No inference was repeated. The [original totals](../phase2/continuation/outcomes.json) are unchanged. The additional evidence concerns the 16 applicable patches in the older 60 model assignments. It does not measure performance on the new retrieval cohort.

## What changed

We reused the [diskless VM](../phase2/runtime.md) with no guest network, mounts or credentials. The isolation probes ran again. Each original, accepted and candidate stage starts in a fresh VM. The same [strict classifier](../../backend/runner/replay.py) requires complete setup, call and teardown, no skipped or unobserved cases, a reproducing original and an accepted control that passes every selected test. The result table records passes divided by selected tests. Source trees, draft digests and historical assignments are checked before execution. The [follow-up vectors](verification.json) are local observations without independent attestation.

- Flask 5014 failed during setup because a setuptools deprecation warning became an exception in the fixture. Substituting setuptools 65.5.1 for 75.8.0 restored both fixtures without changing warning policy.
- xarray 4966 and 6461 required Dask. We added Dask 2022.5.2 and its pinned dependencies inside the guest. The original manifests are untouched.
- Both pytest 7432 and 7490 had five truncated preservation test names. During diagnostic collection we found six full parameterized names whose first whitespace-delimited token exactly matched the five original prefixes. One prefix matched two names. We included both and retained all other tests, adding one preservation test in each replay. These expanded suites are sensitivity checks only. The original IDs could not be reconstructed uniquely.

## Results

| Dataset PR | Model | Original | Accepted | Candidate | Decision |
|---|---|---:|---:|---:|---|
| Flask 5014 | 7B | 59/60 | 60/60 | 59/60 | Regression failed |
| xarray 4966 | 7B | 21/25 | 25/25 | 21/25 | All four regressions failed |
| xarray 6461 | 1.5B | 247/248 | 248/248 | 247/248 | Regression failed |
| xarray 6461 | 7B | 247/248 | 248/248 | Collection error | Unknown |
| pytest 7571 | 7B | 14/15 | 15/15 | 7 pass, 7 fail, 1 incomplete | Unknown |
| pytest 7432 | 7B | 78/79 | 79/79 | 78/79 | Regression failed on expanded suite |
| pytest 7490 | 7B | 79/81 | 81/81 | 79/81 | Both regressions failed on expanded suite |

The original comparison found 2 verified repairs, 5 failures and 9 unknowns. With the three new complete judgments on unchanged test identities, those totals become **2 verified, 8 failures and 6 unknowns**. The 1.5B model has 0 verified, 2 failures and 1 unknown. The 7B model has 2 verified, 6 failures and 5 unknowns. Counting the two expanded suites separately gives a sensitivity result of **2 verified, 10 failures and 4 unknowns**. No new passes were established.

The remaining four assignments cannot receive a complete verdict here.

- The 7B xarray 6461 patch raised an unbound local error for `variables_vfunc` during collection. Both controls completed. For 7B pytest 7571, a teardown assertion expected a log record and received none. Both are adverse candidate evidence. Neither constitutes a complete selected-test vector.
- Sphinx 8269 relies on external link checking. We kept networking disabled. No simulated server was substituted for the frozen control.
- Pytest 7521 lists `[100%]` as a test and names a missing nested test file, `test_capsysbinary.py`. Removing just the progress token still leaves an uncollectable file. Discarding either test would change the original denominator.

## Reproduce

Run from `backend` with both requirement sets installed. The first command needs only the checkout and validates the stored vectors, assignments, frozen report hashes and strict decisions. Full replay additionally requires the [original VM prerequisites](../phase2/runtime.md), private reviewed draft cache and original dataset cache. The optional download checks [pinned digests](verification-lock.json) and does not install or run target projects on the host.

```sh
python -B -m pytest tests/test_recover.py -q
python -B -m bench.recover --fetch-wheels
python -B -m bench.recover
```

Inspect the new local output at `.local/vz/phase4/recovery.json` from the repository root. Compare the states, vectors and decisions. Timings and raw guest output hashes can vary. The runner does not update the released report or the historical evaluator.
