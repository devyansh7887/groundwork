# Fresh evaluation cohort

**Thirty additional Python issues across six public repositories.** These cases were held out from ranking and prompt development. The 30 historical issues are now development data. The five historical pilots remain separate. These are public tasks and the repositories partly overlap. No claim of model training independence is warranted.

## Selection before evaluation

Use the same [SWE-bench Verified release](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a), test split, pinned by revision and Parquet SHA-256. The source project and contributor records remain upstream. The benchmark stores links, metadata and hashes. Neither historical fixes nor new tests are redistributed.

Choose six Python projects with remaining candidates and confirmed issue references. Take PRs in increasing numeric order within each project, interleaving projects in the order below. Stop at 30 and continue past exhausted projects. Require a bug report, one confirmed issue, a pre-fix revision, nonempty failure and preservation groups, an independent evaluator patch and a unique case and issue outside the old set. Check the issue number in the PR description and the normalized GitHub title against the first statement line. A public report with an explicit implementation suggestion can be used only if the suggestion can be removed while preserving the reported failure. Never select by patch acceptance, retrieval, model output or a sandbox success.

| Project | Cases | Dataset versions |
| --- | ---: | --- |
| pytest-dev/pytest | 7 | 5.4, 6.0, 6.2, 6.3 |
| sympy/sympy | 7 | 1.0, 1.1 |
| sphinx-doc/sphinx | 7 | 3.2, 3.3, 3.4, 3.5 |
| pydata/xarray | 7 | 0.12, 2022.03, 2022.06 |
| pallets/flask | 1 | 2.3 |
| mwaskom/seaborn | 1 | 0.12 |

[Selection and filters](heldout-selection.json) records PR number, issue number and manually assigned issue category. Reviewed exclusions within the cutoff include these eight cases and the following earlier exclusions recorded in the [historical protocol](../benchmark/README.md). A Sphinx case with no preservation tests is also outside the eligible pool.

| Reason | PRs excluded |
| --- | --- |
| Feature or API requests | seaborn 3069, xarray 3993, Sphinx 7748, 7985, 8035 |
| Multiple or unconfirmed issues | pytest 5840, xarray 4687, Sphinx 8265, 8548 |
| Reference leads to a PR | pytest 5809, Sphinx 8475 |
| Explicit implementation proposed in the title | SymPy 13091 |
| Empty preservation group | Sphinx 8595 |

The data include seven wrong results, five rendering problems, four exceptions, two each for state leakage, reporting and test lifecycle, and eight other categories with one issue each. Dataset difficulty estimates place 12 cases under 15 minutes, 17 from 15 minutes to one hour, and one from one to four hours. No case is rated over four hours. The estimates refer to human effort and are not measurements of local execution time.

## Trust and reproducibility

[Manifest](heldout.json) pins the original repository and environment-setup commit, dataset version, GitHub issue and PR URLs, task difficulty, counts and hashes of both test groups, test and reference diffs, original statement, exact solver input text and safe pre-fix file tree. The tree digest covers a sorted mapping of relative path to file SHA-256 after [bounded archive filtering](../../backend/bench/corpus.py). The evaluator must resolve historical dependencies separately from the environment setup commit and version. These identifiers alone do not establish a reproducible executable image.

The [trusted loader](../../backend/bench/phase2.py) verifies task membership, issue input and source bytes against the pins. Seven reports have predeclared one-based line exclusions covering embedded hints, proposed changes, or a duplicated section. The omissions apply before every retrieval arm and model prompt. The remaining input can still name relevant functions, show stack traces or describe expected behaviour. The source dataset may include edits made after an issue was first posted. No subsequent comments, solution PR, evaluator tests, hints field or future checkout are supplied to the solver. The loader and scoring process must remain outside the model's tool access. Normal tests from the base revision are eligible.

The manifest identifies 42 failing-test and 5,765 preservation-test assignments across 30 tasks. These are counts from the dataset. Each reference patch, evaluator test patch and both together passed separate Git apply checks on the original bytes. This establishes 90 static checks. Functional reproduction, historical fix validation, test preservation and candidate outcomes require the separate trusted execution evidence.

Run from the repository root after creating the project virtual environment and installing both backend requirement files. The first command downloads any missing pinned dataset and archive inputs. An existing cache needs only the second command.

```sh
cd backend
../.venv/bin/python -B -m bench.phase2 --fetch
../.venv/bin/python -B -m bench.phase2
# 30 held-out tasks matched pins, Git accepted all three patch combinations.
```

The original one-time command was `../.venv/bin/python -B -m bench.phase2 --freeze` after caching public GitHub PR and issue pages. Creation is exclusive. Current GitHub titles may drift, so exact replays use the frozen manifest and verified dataset bytes. See [retrieval results](retrieval.md) for the seven-arm comparison and its limitations.
