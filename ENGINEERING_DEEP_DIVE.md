# Defending Groundwork in an engineering interview

## Start with the developer's decision

A contributor sees a bug and wants to know which function to read, which change to try and what evidence supports it. The cheapest baseline is to search the issue words. A model earns its place only when a developer can inspect a better proposal or save investigation time. The project measures location, edit validity and selected test outcomes separately. Developer time saved still needs the [five-person study](docs/phase2/usability.md).

The clearest demonstration is [xarray issue 4627](https://github.com/pydata/xarray/issues/4627). At `a41edc7bf5302f2ea327943c0c48c532b12009bc`, the override branch of `merge_attrs` returned `variable_attrs[0]`. A caller mutating that returned dictionary could change the original. The 7B model proposed `dict(variable_attrs[0])` at line 504. This makes a shallow copy. Values that are themselves mutable are still shared. The [recorded source and patch](frontend/src/xarray.json) let you defend that reading. The [independent replay](docs/phase2/runtime-reviewed.json) establishes exactly one failing regression on the original plus 32 passing tests. Both the accepted and generated changes passed all 33. Nothing here measures every possible merge or proves a patch was accepted upstream.

## Live path and offline evaluation

```mermaid
flowchart LR
  UI[Next.js workbench] --> API[FastAPI]
  API --> GH[Public GitHub snapshot]
  GH --> I[AST and lexical index]
  I --> E[Checked excerpts]
  E --> DB[(SQLite snapshots)]
  DB --> D[Bounded draft session]
  D --> M[Local llama.cpp]
  M --> V[Static analysis and Git]
  V --> UI
  A[Frozen tasks] --> I
  A --> R[Independent offline operator]
  V -. reviewed draft digest .-> R
  R --> G[Disposable Linux guests]
  G --> O[Outcome and test vectors]
  O --> P[Read-only portfolio]
```

FastAPI supports cancellable I/O and server-sent progress without a job broker. The local UI benefits from typed components, bundled fonts and a static build that can be hosted separately. SQLite enforces foreign keys in one process and gives transactional storage without requiring a database service. A shared multi-user deployment would need authentication, scoped ownership and coordination across workers. The current public-facing candidate is the static export only.

```mermaid
sequenceDiagram
  participant User
  participant API
  participant GitHub
  participant Cache
  participant Solver
  User->>API: Submit issue and optional revision
  API->>GitHub: Resolve visibility, issue, tree and commit
  API->>Cache: Match the full analysis context
  alt Usable hit
    Cache-->>API: Snapshot under a fresh analysis ID
  else Miss or incomplete download
    API->>GitHub: Fetch bounded blobs at the commit
    API->>API: Parse, rank and validate citations
    API->>Cache: Store immutable result
  end
  API-->>User: Progress and evidence
  User->>API: Explicit draft request
  API->>Solver: Observed source windows and issue
  Solver-->>API: Validated edit or reason for stopping
  API-->>User: Reviewable result and individual check states
```

## Where the evidence comes from

1. [Ingestor lines 41–114](backend/ingestor.py#L41-L114) limits accepted URLs and ranks paths before paying for blobs. Explicit filename mentions, production code, title overlap and size help choose 128 files within 4 MiB. Hybrid permits 256 KiB per file. The original cap was 128 KiB. [Lines 229–296](backend/ingestor.py#L229-L296) check lengths, Git blob hashes and UTF-8. Six requests per batch constrain bursts. Filtering and a partial tree can hide the correct fix.
2. [Cartographer lines 63–204](backend/cartographer.py#L63-L204) walks Python AST nodes and uses Tree-sitter for JS and TypeScript. Parsing avoids imports and preserves line coordinates. [Lines 223–296](backend/cartographer.py#L223-L296) link static names. A call through a runtime-selected object can have several plausible implementations. Static links are leads.
3. [Retrieval lines 221–289](backend/retrieval.py#L221-L289) weight issue terms and locate a neighborhood. [Lines 291–344](backend/retrieval.py#L291-L344) exclude stale fingerprints, compute inverse frequency, consider path and traceback hints and break ties by path. The graph arm propagates scores. Hybrid uses direct hints and discounts auxiliary files. A vector store would introduce another model, index lifecycle and latency. There is no measured embedding comparison here.
4. [Evidence lines 22–80](backend/evidence.py#L22-L80) checks revision, file digest, range, literal text and symbol context. An exact quote can still be the wrong function. Distinguish an observed line, a static relationship, a hypothesis about behaviour and an executed check. A contradictory citation must fail even if the issue contains a convincing instruction.

## Why the ranking changed

Read the [seven-arm report](docs/phase2/retrieval-heldout.report.json) with the [selection protocol](docs/phase2/heldout.md). Training contamination remains possible for public issues. Thirty old tasks became development data. Another 30 in six projects use locked statements and trees. The solver sees historical issue input and pre-fix files. Accepted patches and evaluator tests belong to the scoring side. Preserve the split when adding data.

| Fresh measurement | Keyword | Lexical | Graph | Hybrid |
|---|---:|---:|---:|---:|
| Sample contains target | 27 | 27 | 27 | 28 |
| First file hits | 5 | 14 | 14 | 22 |
| First three hit | 9 | 22 | 22 | 24 |
| First five hit | 14 | 23 | 23 | 25 |
| Mean reciprocal rank at 8 | .279 | .613 | .596 | .774 |
| Functions matched of 52 | 2 | 2 | 2 | 3 |
| Old lines visible of 113 | 10 | 13 | 13 | 12 |

A hit counts an issue once if any accepted implementation path appears in the first k. Reciprocal rank gives 1 for first, 0.5 for second, zero beyond eight. Only 20 cases have eligible changed functions. Hybrid matches one in 3/20 cases. Only 21 have replaced original lines. Hybrid sees one in 5/21 and just 12/113 individual lines. An insertion has no old line to match. Across 2,386 context lines the old-line overlap is roughly 0.5%, a narrow proxy for precision that undervalues supporting context.

Hybrid won five paired top-three comparisons with lexical, lost three and tied 22. The estimated gain of 6.7 percentage points has a paired 95% interval of −13.3 to +23.3. Sampling alone lifted graph from 22 to 23 and left lexical at 22. Hybrid meets the 80% top-three goal and misses the 95% sampling goal. It earns the default primarily on top-one placement. The next research question is how to choose better within-file windows, evaluated on new cases. Test before adding a semantic index.

### Why the line labels needed an audit

The original scorer used hunk header positions. Git may apply an otherwise exact hunk at a different location. [The follow-up](backend/bench/localize.py#L20-L117) checked full original hunk text against each pre-fix snapshot. A single held-out case had 21 hunks offset by four lines. Correcting those coordinates changed the denominators and the result to 3/49 function midpoints and 8/113 lines. Forty of those 49 functions were in top-three files, yet the excerpts touched only seven. Midpoint scoring is stricter than overlap. Either definition exposes a large gap.

[The live refinement](backend/localize.py#L11-L73) keeps file order and skips long docstrings when a unique function's first executable statement fell outside its definition window. Because the definition leaves the quote, the result becomes an excerpt. Ambiguous names, tracebacks and stale data keep the old result. Development changed from 43 to 44 of 205 lines with 25 fewer context lines. This small gain does not improve the recorded function count. We did not retroactively replace the evidence supplied to the models.

## The model boundary

[Provider lines 26–45 and 104–178](backend/provider.py#L26-L178) configure one model per process, a fixed endpoint and bounded generation. A keyless workbench remains useful. For the evaluated path set `GROUNDWORK_SOLVER=structured`. The original one-line editor remains the compatibility mode. [Session lines 50–146](backend/solver.py#L50-L146) records steps and counters. [The loop from line 229](backend/solver.py#L229-L389) starts with observed excerpts, asks for an edit, expansion or abstention and stops after at most two model calls, eight tools or 70 seconds. Context expansion can spend the second call. A repeated action terminates. No private model reasoning is requested.

[Structured edits lines 49–93](backend/structured_edits.py#L49-L93) generate identifiers from reviewed windows. The model cannot invent a file outside that map. [Validation and construction from line 94](backend/structured_edits.py#L94-L253) check syntax, overlapping ranges and risky changes and assemble a unified diff locally. [Static guards](backend/edit_checks.py#L106-L185) are conservative heuristics. Git must produce the expected bytes in scratch storage. A syntactically valid change can duplicate a condition or change the wrong branch. The independent callback accepts only coarse verdicts. Its repair transitions have controlled tests. The paired measurement used static feedback only and replayed candidates separately after generation. It cannot establish improvement from live test-guided repair.

Both Qwen2.5-Coder models use Q4_K_M on llama.cpp, an 8,192-token context, 384 output tokens per call, temperature zero and seed 872. Quantization makes local inference feasible on a 16 GiB Mac. The first five [paired observations](docs/phase2/models/README.md) cost zero API dollars. A larger model used more time and memory even while using fewer tokens on those pairs. Sampled process RSS misses some unified memory use. The wall clock excludes server launch. Zero API fees do not imply zero energy cost.

### What changed after examining errors

In the [combined comparison](docs/phase2/continuation/README.md), 1.5B repeated an edit on 18 tasks, 7B on 13. Neither explicitly abstained. Both proposed edits on 28 tasks. Only three smaller-model and thirteen larger-model patches applied. The larger model produced two confirmed repairs on the 30 tasks. The static correction budget yielded just one extra applicable edit for 1.5B, with an inconclusive runtime check. This provides no measured case for adding more retries.

[Live publication review](backend/draft_review.py#L12-L78) checks for adjacent duplicated conditions and identical literal replacements before storing a download. It also suppresses summaries that appear to assert a test outcome. These checks leave the original application and attempt records intact. They are conservative heuristics and do not establish semantic equivalence. Synthetic API tests confirm a false assertion cannot make the checks pass. No improvement in repair rate has been measured from these changes.

## Test the claim, then preserve the evidence

The offline [replay](backend/runner/replay.py#L92-L266) admits reviewed hashes. [Apple Virtualization](https://developer.apple.com/documentation/virtualization/vzlinuxbootloader) boots Linux from a kernel and a [RAM archive](https://www.kernel.org/doc/html/latest/filesystems/ramfs-rootfs-initramfs.html). [Guest.swift lines 10–28](backend/runner/Guest.swift#L10-L28) give one vCPU and 1 GiB with a serial output pipe and entropy device. No networking, shared folders, disks or VM control sockets are attached. The host only processes data and applies reviewed patches. The guest's trusted init drops privileges before importing target code. [Init lines 30–105](backend/runner/init.py#L30-L105) enforce resource, duration and output bounds. The [host watchdog](backend/runner/machine.py#L17-L84) also bounds serial output and kills a stuck launcher. A VM costs startup time and constrains portability but avoids a shared host kernel for untrusted Python.

The operator starts three fresh guests with identical evaluator tests. First require all failure tests to fail and preservation tests to pass. Then require every test on the accepted fix to pass. Finally apply the generated patch against pristine files with those tests and require the same all-pass vector. [Worker lines 54–105](backend/runner/worker.py#L54-L105) track setup, call and teardown. Missing, skipped, duplicate and setup-error outcomes block success. The distinction matters for network-dependent Requests tests. Disabling the network invalidates some original and accepted controls. Mark those outcomes unknown.

Separate digests and signatures detect changes after measurement when the operator key is trusted. They do not make a guest's pytest hooks immune to a deliberately malicious in-process plugin. This is a reviewed local benchmark, never an unattended runner for arbitrary user diffs. A passing vector establishes the selected tests on a reconstructed dependency set. It does not establish maintainer approval or full-suite correctness.

Six complete continuation judgments have signed [receipts](docs/phase2/continuation/receipts). [The reconciliation command](backend/bench/outcomes.py#L22-L158) checks task and patch binding, stored vector counts, public keys and signatures. Its offline dataset mode also validates the individual hidden IDs against the pinned groups. Xarray and the historical pytest evidence predate receipts. On [Sphinx #8452](https://github.com/sphinx-doc/sphinx/issues/8452), 17 existing passes coexisted with a failing target test. Reproduction and preservation answer different questions.

## Operational decisions

[The request boundary](backend/http_limits.py#L17-L89) checks declared and accumulated bytes before JSON parsing. [The pipeline](backend/pipeline.py#L70-L193) limits concurrent work, uses a deadline and offloads parsing to threads. Cancelling a coroutine can leave a short thread job finishing. CPU-heavy hostile inputs need stronger separation before exposing live processing. [SQLite lines 34–154](backend/cache_manager.py#L34-L154) store compact immutable snapshots and expiring analysis aliases. Reuse must preserve the original acquisition time even on frequent visits. Incomplete results are still inspectable. A subsequent analysis retries missing downloads. The [local load study](docs/phase2/load.md) measures reads only.

[Telemetry lines 71–139](backend/telemetry.py#L71-L139) supplies task, run, target and implementation identity through context variables. Nested spans describe real calls. Dependencies express logical prerequisites when spans are siblings. The HTTP request ID correlates with the trace. Local JSONL and a loopback OTLP receiver are opt-in. Inspect status, latency, tools and token counts without collecting issue text or prompts. A missing trace is not a success or failure label. See [operations](docs/phase2/operations.md).

## Questions to practise

- **Why is 24/30 insufficient evidence of a repair system?** It scores file placement. The same windows missed 101 of 113 changed old lines. Generation, application, reproduction and preservation all have their own denominators.
- **What would you do about a fluent but incorrect claim?** Ask which part is directly observable. Verify its source and keep the behavioural prediction labelled as an inference until an independent test observes it.
- **Can a solver choose easier tests?** No test IDs or commands come from its response. The evaluator derives the groups from the frozen task. Even a missing preservation test blocks verification.
- **Why use aliases on a cache hit?** Sharing the whole analysis identity would also share draft ownership. Copying every payload would evict unrelated work and reset expiration. Aliases reference one acquisition with separate scopes.
- **What would you deploy first?** The read-only export. The live service needs identity, quotas, operational monitoring and multi-user storage decisions. A loopback load check cannot establish public capacity.
- **What should I study next?** Recompute the paired interval in [bench/report.py lines 230–267](backend/bench/report.py#L230-L267), trace one AST mention through the ranker, inspect a rejected multi-file edit, then compare the three xarray vectors. Study cancellation, SQLite transaction boundaries and VM trust before scaling the service.
