# Groundwork work log

Base `6e039ca1a8dd403d3babb071a49da400184fa1d1` on main. Local branch
`feature/issue-workbench-6e039ca`. Kit kept outside Git. No push, deployment,
paid inference, repository execution or contact with maintainers.

## Acceptance criteria set before implementation

A developer new to a Python project can locate the likely edit, inspect the
source and tell exactly which checks ran. Compare top-three localisation
against keyword search on the same pre-fix files. Keep lexical ranking as the
default until graph ranking justifies the extra complexity. Evaluate repairs
separately from retrieval. Require independent execution evidence for a solve.

1. Baseline captured, supplied patch checked and integrated. Strict CI, no tracked bytecode.
2. Public-only commit-pinned acquisition, bounded storage, immutable follow-ups including restart, concurrency, refresh, stale and offline tests.
3. Inspectable Python and JS/TS windows, narrow observation checks, negative tests for false claims, exact excerpts and scope.
4. Opt-in asynchronous structured edits, isolated apply check, failed attempt retained, no execution without trusted isolation. Metadata-only nested traces.
5. Offline one-click example and live path, truthful statuses, desktop/mobile browser tests, keyboard access, production build and visual review.
6. Historical selection rule, fixed comparison, raw evidence and uncertainty. Report missing execution and human review separately. Rehearse from a clean checkout and review diff before release.

## Initial inspection

- Git clone matched reviewed SHA. Reviewed kit, frontend instructions, project inventory, CI, sources, dependency manifests and original tests. No local product changes.
- Original GitHub lookups and follow-ups use mutable URL state. Model keys rotate between providers. A definition can mark behaviour verified. Build ignores TS errors. Patch test applies a hardcoded example. Old README claims exceed evidence.
- `git apply --check` succeeded. Baseline installs underway. System has Python 3.9, bundled Node 24 but no npm on PATH. Bootstrapping uv and npm under ignored .local. No Docker, Podman or local model runtime found.
- Next steps are to record baseline, test starter patch, then implement and verify each slice above.

## First checkpoints

- `git apply --check`, `git apply`, `git diff --check`, then `python -B -m unittest discover -s tests -p test_analysis_contract.py` passed (13 tests). Starter commit 05b6c9d. Git had no author configured, so local commits use Codex <codex@localhost>.
- Kept unmodified and patch-only exports under ignored .local to run original suites during installs. Original npm ci succeeded. Lint reported 97 errors and 48 warnings. TypeScript passed. Bundled Node could not load Next SWC on macOS.
- `python -B -m pytest -q tests/test_{cartographer,retrieval,evidence,analysis_contract}.py` passed 48 tests on Python 3.12. Pinned Click issue 3903 fetched at 2247b35ea1c47c727d7a06e51fa280e12a863ff6 with 84 source files, two oversized. No repository code executed.
- Pilot five cases and 30 separate cases processed offline after public data acquisition. On 30, keyword hit 8, lexical 18 and graph 19. Graph won two and lost one against lexical. Keep lexical by default. Model and sandbox work tracked separately.
- Pending API integration tests, review of historical evidence, UI validation, fresh checkout and final documentation.
