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
