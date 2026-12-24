# Five-developer usability study

**Prepared, unrun.** No invitations, responses or human scores. Obtain permission before recruiting. Enroll five consenting developers who did not build Groundwork and have no prior knowledge of the study issues. Log withdrawals and exclusions in aggregate. Never replace a person with a model or author.

## Setup and consent

Use the same laptop, clean browser profile and editor with no AI assistants, repository history or execution rights. Use the [paired protocol](../benchmark/reviewers.md) for the matched Requests tasks, pre-fix SHAs, issue text checks and order assignment. Record build revision, viewport, ranker, cache state and any deviation. Disable drafting. Serve the separate [read-only replay](product.md) locally. Keep answers, historical fixes and evaluation tests out of view. Never install or execute the target repository.

Read this aloud before recording anything.

> We are testing the tool. With permission we will record anonymous task times, errors and diagnosis scores. There are no screen, voice or video recordings. We may report grouped findings, including failures. Leave out names, private code and credentials. Stop or skip a task at any time. You may withdraw before we pool the results. After pooling we cannot identify individual responses. May we proceed?

Proceed only after explicit consent. Keep a count of consents separately. Assign a random session code without a name or contact list. Use arrival order only for the paired schedule. Keep the moderator sheet separate from comments.

## Tasks and scoring

1. **Paired diagnosis, eight minutes per task.** Follow the [moderator prompts and order table](../benchmark/reviewers.md#moderator-preparation). Use Requests issues 2316 and 2930, alternating plain editor with editor plus Groundwork. Time from first view of the issue through the final answer, including tool latency. Stop on timeout. Require the right implementation location, a correct cause and a plausible change. Record the proposed falsifying test separately. A second reviewer blinded to condition scores each diagnosis against the accepted patch and test. Log alternative defensible solutions before revealing the condition.
2. **Optional reuse.** Offer a third unrelated read-only issue with both tools available. Ask which approach they prefer, then record actual use separately. Count a decline as missing reuse evidence. Never coach them toward Groundwork.
3. **Replay, 30 seconds.** Show the static homepage. Ask “What does this tool help you do, and what did the checks establish about this edit?” Require both a source-level diagnosis and a correct account of patch application versus runtime evidence. Record any unsupported belief that the product proved a fix.
4. **Inspection, two minutes.** Ask “Which line changed, what changed there, and where did a retrieval method miss its target?” Require pinned source, a correct description of the diff and one concrete failure with its cause. For the original pytest replay the answer is line 289 of `src/_pytest/python.py`, which stops removing a period. One failure is Pylint #6471, where the sample omitted both target files. Time the full task. Record navigation errors, use of checks and any intervention.

Run the blind diagnosis before the portfolio walkthrough because the benchmark contains links to accepted changes. Do not let users consult the benchmark, issue comments or reference links during the paired section. Reset editor and browser state between tasks. Report if anyone saw a reference early and exclude that pair from the primary comparison.

## Anonymous collection

Copy this header into a private, local moderator sheet. Keep one row per task. Blank means unavailable. Store only category codes and durations, never identities, free text or exact session timestamps.

```csv
session,task,condition,order,cache,seconds,timeout,skipped,correct_location,correct_cause,plausible_change,falsifying_test,diagnosis,understands_checks,unsupported_fix_claim,explains_failure,misleading_evidence,intervention,preferred_tool,observed_tool
```

For private responses, open [feedback.html](../../frontend/study/feedback.html) directly on a shared offline laptop. Each participant can skip, preview, change or clear answers before choosing **Save feedback on this computer**. There is no submission endpoint, telemetry, participant code or timestamp in the JSON. The form is outside the exported site. Use a fresh local browser profile without sync. Avoid observing responses. Clear the form between participants. Clearing the form leaves existing downloads intact.

Before pooling, honor withdrawals and remove identifying details from comments. Have a reviewer pool the five responses without file names, download order or metadata. Keep participant files out of Git. Avoid publishing quotes or linking responses to the moderator sheet. Agree on a retention deadline and consented disposal plan before recruitment.

## Decision rules

Report the number eligible, paired, timed out, withdrawn and missing for each measure. Compare paired diagnosis counts and individual times for correct pairs. Show timeouts separately. Flag a redesign if fewer than four of five can explain the replay in 30 seconds or inspect the evidence in two minutes, or if anyone mistakes an untested patch for a verified repair. These are usability targets. Five sessions cannot establish productivity gains or population-wide effectiveness.
