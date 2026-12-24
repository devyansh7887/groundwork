# Independent execution and its limits

Three reviewed model patches passed all selected tests in local Linux guests. Two belong to the 30 paired issues, one to the older development study. No inference was repeated to obtain these outcomes. The review does not establish full-suite compatibility, acceptance upstream or independent human validation.

| Issue | Cohort | Model | Original | Accepted | Candidate | Local evidence |
|---|---|---|---:|---:|---:|---|
| [xarray #4627](https://github.com/pydata/xarray/issues/4627) | First five | 7B | 32/33 | 33/33 | 33/33 | [Vectors](runtime-reviewed.json), draft 58ca2c11 |
| [SymPy #12092](https://github.com/sympy/sympy/issues/12092) | Next 25 | 7B | 43/44 | 44/44 | 44/44 | [Vectors](runtime-continuation.json), [signed receipt](continuation/receipts/1a2301a75583d91a1a77fc252aebe7a03b42fdf6b6fa696ddb8678b216c00ae8.json), draft d5e58005 |
| [pytest #6189](https://github.com/pytest-dev/pytest/issues/6189) | Historical | 1.5B | 72/73 | 73/73 | 73/73 | [Vectors](runtime-pytest.json), draft cc582843 |

Each original failed exactly its designated regression. Preservation tests passed on all three stages. In xarray the generated shallow copy separates the outer dictionaries. In SymPy the draft evaluates the result of the implementation callback before passing it to Float. In pytest the draft removes the final string substitution. These explanations describe the edits. The behavior claim extends only to the named test sets.

## How to interpret failures

For the paired runs, seven of sixteen applicable drafts received complete judgments. All seven preserved existing tests. Five left the target regression unresolved. These include both models on Sphinx 8593 and 7B on Sphinx 8459, pytest 7982 and SymPy 13031. Numbers here identify the dataset PR, which can differ from the issue. For example, [Sphinx issue 8452](https://github.com/sphinx-doc/sphinx/issues/8452) corresponds to PR 8459. The accepted implementation passed 18/18 while the candidate passed only the 17 preservation tests.

The nine unknowns remain in all assignment totals.

| PR or task | Model | Why no judgment |
|---|---|---|
| Flask 5014 | 7B | Two incomplete fixture lifecycles on the accepted control |
| pytest 7432 and 7490 | 7B | Five expected IDs absent in each suite |
| pytest 7521 | 7B | An evaluator entry was the progress marker `[100%]`. Rejected before boot. |
| pytest 7571 | 7B | Candidate had seven failures and one incomplete lifecycle. Treat as adverse partial evidence. |
| Sphinx 8269 | 1.5B | Network-dependent control failed in the disconnected guest |
| xarray 4966 | 7B | One skipped test |
| xarray 6461 | Both | 89 skips in the controls. The 7B candidate also failed collection. |

The [historical first pass](runtime-original.json) preserved dependency and network failures. The [second pass](runtime-reviewed.json) supplies pytest build-version metadata, and the [pytest follow-up](runtime-pytest.json) restores the repository's pytester plugin. Later reports supersede only overlapping cases. Across nine unique historical drafts, one verified, two failed regression tests and six lacked a valid decision. Those results never enter the paired 30.

## Trust and reproduction

The solver sees issue text and a sampled pre-fix tree. The benchmark operator separately checks reviewed row digests and exact patch bytes, validates the tree and applies the independent test patch. A pristine RAM image boots for each of the original, accepted and proposed variants. Shared controls are reused across identical cases. Test identities come from the dataset. SymPy's bare names are qualified with the unique evaluator module. The runner refuses unknown paths and duplicates. A malformed group now yields a per-case failure instead of aborting the rest of the batch.

The [launcher](../../backend/runner/Guest.swift), [image pins](../../backend/runner/lock.json), [guest init](../../backend/runner/init.py), [reporter](../../backend/runner/worker.py) and [watchdog](../../backend/runner/machine.py) form an offline Apple Silicon facility. The diskless guest uses an Alpine ARM kernel and selected Python 3.9.25 slim Bookworm files. Dependency wheels are checked by digest. Historical compatibility is established by controls, not assumed from package versions. The worker runs as UID 65534 with no new privileges, one vCPU, a 1 GiB VM, 700 MiB address-space cap, 32 processes, 96 descriptors, 8 MiB file limit, 30 CPU seconds, 34 seconds guest wall time and 40 seconds host timeout. The serial reader limits output independently. Init bounds captured output around 1 MiB. No host shares, network interface, management socket or host credentials are provided.

Each result vector orders failure tests then preservation tests. P and F are completed passes and failures. U means unobserved, S skipped and X an incomplete or ambiguous lifecycle. A valid original must have every expected F followed by every expected P. The accepted control must contain only P. A successful candidate requires only P. Never infer a verdict from stdout or an exit code alone.

The [continuation](runtime-continuation.json) records two batches separated by a malformed evaluator ID. The initial batch was interrupted before running that task. The second resumed with remaining valid groups. The invalid entry was preserved explicitly. Six complete results have Ed25519 receipts bound to model config, revision, task, sample, patch, runner and environment. The operator used separate ephemeral keys. Stored public keys allow consistency checks, without external identity attestation. The original xarray and pytest evidence predates signing. The worker shares a Python interpreter with the upstream pytest hooks, so only reviewed patch digests qualify. The application exposes no execution route.

Run from `backend/` with both requirement files installed. The first command needs only the checkout. The second also checks test identities against the original pinned dataset cache.

```sh
python -B -m bench.outcomes
python -B -m bench.outcomes --offline-dataset
```

A full replay needs the reviewed patch bytes in `.local/bench/drafts`, the cached archives and dataset, Apple Silicon with Virtualization.framework and Swift command-line tools. The checked-in records omit private raw generations. An unrelated clone can inspect and verify the saved results without these raw inputs. Setup and execution are separate.

```sh
python -B -m runner.prepare --offline
GROUNDWORK_TRACE=../.local/replay.trace python -B -m runner.replay pydata__xarray-4629 sympy__sympy-12096
```

Omit `--offline` only to acquire missing pinned environment inputs. The offline preparation was validated on this machine. A new download of a changed upstream kernel will fail the digest check. Never substitute an unreviewed image. With no case arguments the command selects all reviewed assignments. Reports and signed records go to a fresh directory under `.local/vz`. No target repository gets installed or executed on macOS.
