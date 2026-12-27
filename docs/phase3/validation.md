# Contributor workflow validation

## Release criteria

A first-time contributor should be able to choose a promising bug, identify a relevant source location, stage a regression, preserve it while editing, recover after refresh and prepare a reviewable PR. No hosted model, credentials, automatic writes or analytics are required.

- Run `make check`. The helper tests cover missing evidence, failed assertions, skipped cases, fresh XML and stable test IDs. Browser checks cover matching, source ranking, local storage, error interpretation, local patch editing, PR drafts and GitHub check and review responses.
- With an empty profile, explore [Tablib](https://github.com/jazzband/tablib), select Python and open [#787](https://github.com/jazzband/tablib/issues/787). Check that the guide cites the subset implementation, offers a test sketch and allows an explicit local save. Reload and confirm that submission requires renewed confirmation.
- Check [go-chi #1309](https://github.com/go-chi/chi/issues/1309) and [date-fns #4720](https://github.com/date-fns/date-fns/issues/4720) on both widths. Compare the suggested location with the report. The examples can change upstream.
- Verify Vercel serves the merge SHA, no backend functions and a byte-identical helper. Do not send a test submission to an upstream repository.

## Real issue checks

These three repositories were outside Groundwork’s previous fixtures. They were chosen for accessible public bug reports. This is a smoke test with potentially informative issue links and PR metadata. It does not estimate accuracy on random bugs. A single local desktop run including browser interactions took 7.3, 5.9 and 6.4 seconds respectively.

| Issue | Leading excerpt on first run | Scope |
| --- | --- | --- |
| Tablib 787 | src/tablib/core.py 846–873 | Report names this location. Exercised real before and after reports and a local edit. |
| go-chi 1309 | middleware/compress.go 41–68 | Source discovery and navigation only |
| date-fns 4720 | pkgs/core/src/intlFormatDistance/index.ts 156–183 | Source discovery and navigation only |

On [Tablib b5181e1](https://github.com/jazzband/tablib/blob/b5181e1f0932b1ef7d424a9a91de2af896162047/src/tablib/core.py#L857), a focused unittest compared filtering after a column projection with expected tagged row IDs. Two controls checked that untagged rows remained and tags were independent. The original code returned an empty list for the filtered projection. The local change passed row tags through append following the reporter’s suggestion. The isolated run moved from 2/3 to 3/3 with unchanged test bytes. Groundwork identified an existing [PR #788](https://github.com/jazzband/tablib/pull/788). No duplicate submission, full upstream suite or maintainer review of our local change. This is a human-directed edit, outside the model comparison.

## Measuring beginner outcomes

Recruit only consenting volunteers. Compare a GitHub-only baseline with Groundwork on two matched, unfamiliar tasks in randomized order. Allow users to stop without explanation. Record time to find the relevant function, time to reproduce, errors, requests for help, completion and maintainer feedback. Count all attempts, including abandoning the task. Never pressure users to submit work to meet a quota. Only eligible genuine work belongs upstream.

For a pilot, target 20 developers across 10 repositories. Report unique participants and per-step denominators. Follow up with consent for submissions, merges and return usage after 30 days. Publish aggregate numbers only. No participants, time savings, accepted PRs or retention are claimed by this release.
