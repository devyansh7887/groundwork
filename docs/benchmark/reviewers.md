# Five-developer review protocol

Status is pending. No participants were contacted and no observations were collected. Use only consenting developers who did not build Groundwork and are unfamiliar with these two historical issues. Report overlap, withdrawals and prior familiarity. An author or model cannot substitute for a participant.

## Moderator preparation

Use the same computer, plain editor with search, read-only pre-fix tree and historical issue statement in both conditions. Disable extensions, code execution, AI assistants, issue comments and repository history. Keep the accepted changes, dataset files, evaluator tests and scoring notes away from participants. Do not run or install target code. Give participants only the frozen issue text and pre-fix source. Use the [manifest](manifest.json) for the exact statement hash and revision.

* Task A uses Requests issue 2316 at `091991be0da19de9108dbe5e3752917fea3d7fdc`.
* Task B uses Requests issue 2930 at `5f7a3a74aab1625c2bb65f643197ee885e3da576`.

Both historical reports concern string or byte handling in the same Python library. Each accepted change touched one implementation file and replaced at most two old lines. This match controls repository and approximate edit size. It does not guarantee equal difficulty.

For the assisted condition, prepare the local Groundwork UI with the issue URL and full SHA entered. Use the default lexical ranker with drafting disabled. Confirm the returned SHA and issue text match the frozen record, allowing only line-ending differences and trailing whitespace. If the live issue drifted, suspend that task and record the mismatch. Start both tasks with the same preloaded source access. Record whether the product cache was warm. Include product waiting time in the clock. Do not reveal the reference change or coach users toward a file.

Assign anonymous IDs in arrival order. The first four participants balance tool order and task order. With five people the unavoidable extra condition is fixed in advance.

| ID | First task | Second task |
| --- | --- | --- |
| P01 | A with editor | B with editor and Groundwork |
| P02 | B with editor | A with editor and Groundwork |
| P03 | A with editor and Groundwork | B with editor |
| P04 | B with editor and Groundwork | A with editor |
| P05 | A with editor | B with editor and Groundwork |

## Read aloud

> We are testing the tool. You can stop at any time or skip either task. With your consent, we will keep anonymous timing, diagnosis, errors and feedback. Please share no private code, credentials or identifying details. We will not record audio, video or your screen. We may publish anonymous aggregate results, including negative findings. Do you consent?

Proceed only after explicit consent. Start a separate eight-minute timer when each issue becomes visible.

> Find the smallest place you would change to address this issue. Tell me the file and function or exact lines, why the problem occurs, the change you would try and one test that could prove you wrong. Please identify anything that misled you. You may say that you cannot tell. Do not execute code or consult other tools.

Stop at a committed answer, withdrawal or eight minutes. Between tasks reset editor tabs and product state. Give no correctness feedback until both are complete. Afterwards ask, “What would you use for a third issue if you could choose freely, and why?” Record the choice without prompting participants to use Groundwork. Keep stated preference separate from actual voluntary reuse.

## Anonymous response template

Copy one row per task. Leave unavailable values blank. Keep consent separately from results.

```csv
id,task,order,condition,consent,prior_familiarity,cache_state,seconds,timeout,withdrawal,file,symbol_or_lines,cause,proposed_change,falsifying_test,correct_diagnosis,failure_category,misleading_evidence,third_task_choice,observed_voluntary_reuse,anonymous_comment
```

Have a reviewer blinded to condition compare each diagnosis against the accepted change and regression test. Require a matching implementation location, correct cause and plausible corrective action for a correct diagnosis. Record alternate defensible solutions and disagreements before revealing tool use. Report paired correctness, times for both tasks, timeouts, failures, misleading evidence and reuse with actual denominators. Separate withdrawals. Preserve negative cases and report the order imbalance. Five participants support a formative study only.
