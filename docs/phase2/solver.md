# Structured drafting and evaluation

## Acceptance criteria before implementation

A developer needs a small, reviewable Python change linked to exact source. The historical single-line mode is the compatibility baseline. A draft that applies cleanly still needs independent regression and preservation checks.

- Preserve line mode, the existing API fields and keyless operation. Hosted generation requires explicit opt-in. Stop on cancellation, timeout, refusal, exhausted context, repeated actions or unavailable infrastructure.
- Bound calls, context, output tokens and tool use. Check every proposed line against observed, commit-pinned source. Issue and repository text remain untrusted. Never expose the evaluator, secrets, arbitrary shell or filesystem access.
- Support small replacements, insertions, deletions and multiple files. Reject conflicting edits, out-of-context changes, unsafe paths, placeholder changes, invalid syntax, new unresolved names, dangerous imports and dropped effects. Require exact Git output against pristine bytes.
- Keep every attempt, its failure class, usage and timing. Separate structural and application checks from reproduction, regression and preservation. Consume only a typed verdict for one correction. Never infer a pass from generated text.
- Compare the same development tasks on checked, local weights. Freeze code, prompts, inference options and task list before fresh cases. Measure first and corrected outcomes separately, with missing execution counted explicitly. Keep raw proposals and diffs local. Publish only sanitized observations and content digests.
