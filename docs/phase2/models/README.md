# Paired local drafting check

**Two applicable drafts in five cases on 7B. None on 1.5B. One later confirmed fix.** The [follow-up VM replay](../runtime-reviewed.json) verified xarray on 33 selected tests. Two Flask setup errors prevent a verdict. The original inference logs retain the status at generation time. Five pairs do not establish a reliable model advantage.

## Protocol

The [acceptance criteria](../solver.md) and [frozen configuration](solver.config.json) precede inference. We limited the comparison to the first five cases in held-out manifest order to bound local runtime. These were previously used for retrieval evaluation. No cases were swapped or removed. Historical pilots and development cases are excluded. Only hybrid ranking with improved sampling was run for both models. The config lists additional arms allowed by the runner, not additional observations.

Qwen2.5-Coder Instruct Q4_K_M ran sequentially, 7B first, on an Apple M5 with 16 GiB unified memory. Both servers used the same llama.cpp build, one slot, 8,192 context, 384 output per call, greedy decoding, seed 872, up to two calls and eight tools within 70 seconds. A retry receives a diagnostic so total token usage can differ. Model SHA-256, prompt and code hashes are in the config. The report checks each input statement, commit, sample and top three paths against the manifest and saved retrieval records. Telemetry code is outside the configuration digest and was under development during the experiment.

## Results

| Per five issues | 1.5B | 7B |
|---|---:|---:|
| At least one parsed edit action | 4 | 5 |
| Diff generated after static checks | 0 | 2 |
| Applied on first call | 0 | 2 |
| Applied by final call | 0 | 2 |
| Explicit abstention | 0 | 0 |
| Terminal repeats / truncations / static rejections | 4 / 1 / 0 | 2 / 0 / 1 |
| Calls | 9 | 8 |
| Input / output tokens | 15,187 / 1,114 | 13,425 / 1,147 |
| Total tokens | 16,301 | 14,572 |
| Median seconds per issue | 3.27 | 12.43 |
| Total timed seconds | 17.427 | 69.775 |
| Highest sampled server RSS, MiB | 1,623.1 | 3,143.3 |
| Minimum reported system free percentage | 49% | 20% |
| API fees | $0 | $0 |

The two generated diffs passed Git checks, actual application in a temporary directory and byte comparison. Application conditional on a generated diff was 2/2 for 7B and undefined for 1.5B. The retry added no applicable draft on either model. The first five hybrid retrieval records show four top-three file hits, one function hit in three eligible cases and two of seven replaced reference lines visible. These are retrieval windows, which may differ from the model's bounded context.

[7B records](solver-7b-hybrid.jsonl) lines 4–5 identify the diffs by SHA-256. After generation, both applied again against original snapshot bytes and touched a reference file. The xarray change at `xarray/core/merge.py` line 504 overlaps the single replaced reference line. The Flask change at `src/flask/blueprints.py` line 298 has no comparable deleted reference line. Neither overlap nor Git application demonstrates behavior.

The [1.5B records](solver-1.5b-hybrid.jsonl) and 7B records include attempt timings and failures. Times include offline source preparation and checks, excluding server startup and weight verification. The memory files record Unix seconds, server RSS in KiB and macOS `memory_pressure -Q` free percentage about once per second. RSS omits some unified memory allocations. Sampling can miss peaks. Other development processes shared the machine. Electricity and hardware costs were unmeasured.

## Replay

From the repository root with the local Python environment, reproduce the summary without inference or downloaded model files.

```sh
.venv/bin/python -IB docs/phase2/models/report.py docs/phase2/models | diff -u docs/phase2/models/results.json -
```

A successful comparison prints nothing. Rechecking the two recorded single-file drafts also needs the original offline cache and ignored `.local/bench/drafts/<sha256>.patch` files. The final three fields show application, reference file match and replaced-line overlap.

```sh
.venv/bin/python -IB docs/phase2/models/recheck_drafts.py
# 7b pydata__xarray-4629 xarray/core/merge.py True True True
# 7b pallets__flask-5014 src/flask/blueprints.py True True None
```

For fresh inference, use a new absolute output directory, the offline corpus, the pinned local GGUF files and llama.cpp executable specified in [run.sh](run.sh). Keep loopback port 8089 free. The runner retains sanitized rows in the output directory and raw proposals only in the ignored local cache. No target code runs. Compare the new config against the saved one before attributing differences to the models.

```sh
bash docs/phase2/models/run.sh "$PWD/.local/paired-replay"
.venv/bin/python -IB docs/phase2/models/report.py .local/paired-replay
```
