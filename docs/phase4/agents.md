# How often did an agent resolve the same tasks?

**The 7B model produced 13 applicable drafts on 30 assignments. Two passed the historical functional checks.** Seven other drafts lacked a verdict. Even if all seven had passed, that would give nine confirmed repairs under that protocol. Two larger published systems list 15 and 23 resolutions on the same IDs. The difference warrants investigating the limits of two-call drafting. It does not identify the effect of model size or the agent design.

## Published coding-agent baselines

This is a retrospective join against the [SWE-bench experiment archive](https://github.com/SWE-bench/experiments/tree/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified). The comparison uses two distinct cohorts.

- The [30 historical assignments](../phase2/heldout.md) have both local draft evidence and published agent outcomes. Local prompts could omit explicit solution suggestions. Groundwork limited calls and evaluated selected regression and preservation tests in a separate VM. External submissions used their own budgets, tools, inputs and the benchmark harness.
- Groundwork evaluated retrieval only on the [108 new assignments](protocol.md). The second column of resolution counts gives context on those task IDs. No Groundwork repair rate exists for that cohort. File retrieval and functional resolution measure different outcomes.

| Published submission and result file | Historical IDs resolved | New IDs resolved |
|---|---:|---:|
| [mini-SWE-agent v1.0.0 with Qwen2.5-Coder 32B](https://github.com/SWE-bench/experiments/blob/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20250803_mini-v1.0.0_qwen2-5-coder-32b-instruct/per_instance_details.json) | 2/30 (6.7%) | 11/108 (10.2%) |
| [OpenHands with Qwen3-Coder 30B-A3B](https://github.com/SWE-bench/experiments/blob/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20250805_openhands-Qwen3-Coder-30B-A3B-Instruct/results/results.json) | 15/30 (50.0%) | 59/108 (54.6%) |
| [SWE-agent with Claude Sonnet 4](https://github.com/SWE-bench/experiments/blob/40f164d5b8f1d249bf95a6df8b74b577fd8e519d/evaluation/verified/20250522_sweagent_claude-4-sonnet-20250514/results/results.json) | 23/30 (76.7%) | 67/108 (62.0%) |

The selection spans a larger model from the same family, a different open model and a commercial model. No external agents ran here. The named submissions are illustrative, with no claim of exhaustive coverage, independence from training data or equal compute. The external comparison was outside the frozen retrieval protocol. No inference about causal superiority or time saved follows from these numbers.

Counts use exact instance IDs, including the pull request number in each ID. The mini submission reports 500 individual outcomes. For the other two, absence from the resolved list means no published success. Neither flags missing logs or missing generations on these 138 IDs. No per-task failure explanations can be inferred from absence. The historical 7B and mini systems both reached two positive outcomes but shared only xarray-4629. The other positives were SymPy-12096 for 7B and pytest-7982 for mini.

## Local functional outcomes and resource use

The following numbers preserve the [historical paired run](../phase2/continuation/README.md), including unresolved cases at that checkpoint. Report follow-up VM decisions separately. Every assignment stays in the accuracy and per-issue latency denominator, including one case per arm without an eligible source. Calls exclude these zero-call assignments.

| Qwen2.5-Coder | Applied | Verified / assigned | Regression failed | Unknown | Call median / p95 | Issue median / p95 | Server RSS max | Min system free | Calls / tokens | API fees |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.5B | 3/30 | 0/30 (0%) | 1 | 2 | 1.60 / 3.76 s | 3.74 / 6.96 s | 2,659.9 MiB | 49% | 55 / 102,634 | $0 |
| 7B | 13/30 | 2/30 (6.7%) | 4 | 7 | 8.05 / 13.24 s | 12.42 / 23.30 s | 4,962.8 MiB | 20% | 44 / 83,645 | $0 |

Moving to 7B yielded ten additional applicable patches. Its median per-issue time grew by 3.3× and sampled maximum server RSS by 1.9×. These are descriptive ratios. The two confirmed repairs came from different batches, and the continuation followed inspection of the first five pairs.

[Local setup](../phase2/models/README.md) used llama.cpp, Q4_K_M weights, an Apple M5 with 16 GiB shared memory and one active server. Call time uses the provider field `model_s`. Issue time includes offline preparation and static checks. Both omit model startup, weight verification and subsequent VM testing. Percentiles use nearest rank for p95 and the median of the middle pair for even counts. The roughly one-second RSS samples can miss peaks and omit Metal allocations. Other applications shared the system. Electricity, hardware depreciation and comparable external latency or memory were not measured.

## Reproduce

Use Python 3.11 from the repository root. The first check needs only tracked files. The second downloads the three small pinned result files, checks their SHA-256 values, reconstructs the selected labels and verifies the same summary. Neither command launches an agent.

```sh
python3 -IB docs/phase4/agents.py | diff -u docs/phase4/agents-results.json -
python3 -IB docs/phase4/agents.py --verify-online | diff -u docs/phase4/agents-results.json -
```

The [analysis script](agents.py) checks the frozen manifest, rejects duplicate IDs and reconciles case-level outcomes with the [original report](../phase2/continuation/outcomes.json). [Compact external labels](agents-labels.json) and [individual historical decisions](agents-results.json) let reviewers audit the overlap. For the original receipt and runtime validation procedure, see the [Phase 2 runtime protocol](../phase2/runtime.md).
