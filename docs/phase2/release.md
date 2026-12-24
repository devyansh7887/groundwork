# Phase 2 release review

**Suitable for a read-only portfolio and local investigation. Keep live inference and repository execution private.** Two 7B repairs passed selected independent tests on the 30 paired tasks. A prior pytest patch passed in a separate historical cohort. The system still frequently selects the wrong source region, repeats rejected edits, or cannot reproduce all test conditions. It has no measured human productivity outcome.

## Reproduce the checks

Code checkpoint `e592d40` on feature/issue-workbench-6e039ca was checked from a clean local Git clone with a new Python environment, fresh npm install and an isolated database. The local Mac ran CPython 3.11.18, Node 24.24.0, npm 11 and Chrome. The clean checkout remained unchanged after the run. Dependencies came from the pinned Python requirements using uv, with pip installed for the Makefile. The frontend used npm ci with the existing package cache. No inference or GitHub access is needed by make check.

| Command | Observed output |
|---|---|
| `make check` in the clean checkout | No broken requirements found. Ruff passed. 317 pytest cases passed in 3.77 s. |
| Frontend lint, typecheck and build inside make check | ESLint and TypeScript exited 0. Both Next.js production builds passed. 43 portfolio export entries inspected. No workbench endpoints. |
| `npm run test:e2e` | 44 workbench tests passed in 17.1 s with controlled API responses. |
| `npm run test:portfolio` | 14 tests passed in 8.2 s with a static server and no backend dependency. |
| `cd frontend && node scripts/live-smoke.mjs` in the working checkout | Real public Click issue 3903, hybrid pinned SHA, source lookup and reload succeeded. 8,373 ms desktop cache miss, 323 ms mobile cache hit. No live model call. |
| `cd backend && python -B -m bench.phase2_audit` | 210 development and 210 held-out assignments checked. Parsed output equals the stored audit, ignoring JSON object key order. |
| `cd backend && python -B -m bench.outcomes --offline-dataset` | Both cohorts reconciled and six signed continuation receipts verified with original test identities. |
| [Offline report and recheck commands](continuation/README.md) | 60 assignments, 99 model calls and 14 continuation Git applications reconciled. No new inference. |
| [Load smoke](load.md) | 320/320 successful loopback reads with correct identities. Eight-client p95 7.16 ms. |

Review the [desktop](../../frontend/evidence/desktop-portfolio.png) and [mobile](../../frontend/evidence/mobile-portfolio.png) replay, then the [desktop](../../frontend/evidence/desktop-model-results.png) and [mobile](../../frontend/evidence/mobile-model-results.png) comparison. The scripted browser coverage includes offline navigation, download digest binding, viewport layout, accessibility checks, request failures and browser errors. Human comprehension and physical phone behavior remain untested. No public deployment, external participant contact or paid usage occurred.

## Critical assessment

- **AI and evaluation.** 7B improved application rate with higher latency. Only two of 30 issues have a verified 7B resolution. Nine model drafts overall have unknown outcomes. Repeated edits, stale coordinates and poor within-file selection limit reliability. The paired comparison continued an inspected cohort. Avoid extrapolating to private or unseen projects.
- **Engineering.** Immutable revisions, independent alias expiry, request ceilings and separate test policy reduce failure propagation. The reviewer found cache renewal and degraded reuse during Phase 2. The cache now shares one acquisition and retries incomplete downloads. A conservative filter skips reuse even for some permanent text-format failures. SQLite is deliberately local.
- **Product.** The first screen demonstrates a real issue and edit. The second verified cohort example and the Sphinx failure show why patch application alone is inadequate. The [study](usability.md) still needs independent developers. No conversion, retention, throughput or time-saved claims are supported.
- **Operations.** The [deployment and recovery guide](operations.md) limits public scope to the read-only export. No remote collector, sustained load, live multi-user deployment, production restore or hostile-code certification was tested. Guest controls are intended for reviewed offline inputs. The [Verdikt handoff](trajectories.md) distinguishes real runs from controlled failure tests. No Verdikt implementation is included.
- **Review provenance.** Separate automated agents reviewed localisation, cache behavior, traces and the UI. The local VM ran independently supplied tests. Neither constitutes external human review.

## Scope and rollback

The [line index](changed-lines.txt) records source and test hunks relative to the recovery baseline. Restore a previous local build from a distinct checkout. Keep database backups private and match them to the code version. Vercel root is frontend and the output is portfolio/out. Use the last approved static artifact for rollback. Public deployment, real-user outreach or enabling paid providers require separate authorization.
