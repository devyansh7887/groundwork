import { z } from "zod";
import type { Analysis } from "./snapshots";

const sha = z.string().regex(/^[a-f0-9]{40}$/);
const digest = z.string().regex(/^[a-f0-9]{64}$/);
const path = z.string().min(1).refine(value => value.split("/").every(part => part && part !== "." && part !== ".."));
const record = z.object({
  version: z.literal(1), repo: z.string(), issue: z.number().int(), base: sha, head: sha,
  phase: z.enum(["before", "after"]), clean: z.boolean(), branch: z.string(),
  command: z.array(z.string()).min(1).refine(args => !!args[0]?.trim()), exitCode: z.number().int(),
  changed: z.array(path).min(1).max(500), diffSha256: digest,
  files: z.array(z.object({path, sha256:digest})).min(1).max(500),
  evidence: z.object({
    mode: z.enum(["junit","unittest","script","command"]), testFile: path.nullable(),
    cases: z.array(z.object({id:z.string().trim().min(1),result:z.enum(["passed","failed","skipped"])})),
  }),
});
export type Proof = z.infer<typeof record>;

export function proofLabel(run: Proof) {
  const {cases, mode} = run.evidence;
  if (!cases.length) return "Self-reported " + (mode === "script" ? "script" : "command") +
    " exit " + run.exitCode + ". File fingerprint recorded. No individual test results.";
  const count = (status:string) => cases.filter(t => t.result === status).length;
  return "Self-reported " + cases.length + " cases · " + count("passed") + " passed · " +
    count("failed") + " failed · " + count("skipped") + " skipped";
}

export async function readProof(file: File, data: Analysis, phase: Proof["phase"], before?: Proof) {
  if (file.size > 65536) throw new Error("Choose a Groundwork JSON report under 64 KiB.");
  return parseProof(JSON.parse(await file.text()), data, phase, before);
}

export function parseProof(value: unknown, data: Analysis, phase: Proof["phase"], before?: Proof) {
  const parsed = record.safeParse(value);
  if (!parsed.success) throw new Error("Use a complete JSON report from the latest Groundwork helper. Download it in step 2.");
  const run = parsed.data;
  if (run.phase !== phase || run.repo !== data.repo_url.slice("https://github.com/".length) ||
    run.base !== data.sha || run.issue !== data.issue?.number)
    throw new Error("Wrong phase, repository, issue or base revision. Check your test command.");
  if (run.branch !== "fix-" + run.issue) throw new Error("Run the check on branch fix-" + run.issue + ".");
  const files = new Map(run.files.map(f => [f.path,f.sha256]));
  const changed = new Set(run.changed);
  if (files.size !== run.files.length || changed.size !== run.changed.length || run.files.some(f => !changed.has(f.path)))
    throw new Error("File evidence is inconsistent. Run the helper again from the checkout root.");
  const {cases, mode, testFile} = run.evidence;
  const results = new Map(cases.map(t => [t.id,t.result]));
  const structured = mode === "junit" || mode === "unittest";
  if (structured ? testFile !== null || !cases.length || results.size !== cases.length ||
    !cases.some(t => t.result !== "skipped") || cases.some(t => t.result === "failed") !== (run.exitCode !== 0)
    : !!cases.length || !testFile || !files.has(testFile))
    throw new Error("Missing or inconsistent test results. Run the staged regression without skipping it.");
  if (phase === "before") {
    if (run.head !== run.base || run.clean || files.size !== changed.size || run.exitCode <= 0 || run.exitCode >= 126)
      throw new Error("Stage the failing regression at the starting commit. Check the command and environment first.");
  } else {
    if (!before || JSON.stringify(run.command) !== JSON.stringify(before.command))
      throw new Error("Run the same regression command before and after the change.");
    if (!run.clean || run.exitCode !== 0 || run.base === run.head || before.diffSha256 === run.diffSha256)
      throw new Error("The after run needs a changed, clean commit and a successful test command.");
    if (before.files.some(f => files.get(f.path) !== f.sha256) || before.evidence.testFile !== testFile)
      throw new Error("The regression file changed or disappeared. Restore the same test or repeat step 3 with the revised test.");
    if (changed.size <= before.changed.length)
      throw new Error("Commit a separate fix alongside your unchanged regression file.");
    if (mode !== before.evidence.mode || before.evidence.cases.length !== cases.length ||
      before.evidence.cases.some(t => results.get(t.id) !== (t.result === "skipped" ? "skipped" : "passed")))
      throw new Error("The test IDs or skipped cases changed. Run exactly the original cases and verify each failure now passes.");
  }
  return run;
}
