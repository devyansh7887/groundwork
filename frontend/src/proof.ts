import { z } from "zod";
import type { Analysis } from "./snapshots";

const sha = z.string().regex(/^[a-f0-9]{40}$/);
const record = z.object({
  version: z.literal(1), repo: z.string(), issue: z.number().int(), base: sha, head: sha,
  phase: z.enum(["before", "after"]), clean: z.boolean(), branch: z.string(),
  command: z.array(z.string()).min(1).refine(args => !!args[0]?.trim()), exitCode: z.number().int(),
  changed: z.array(z.string().min(1)).max(500), diffSha256: z.string().regex(/^[a-f0-9]{64}$/),
});
export type Proof = z.infer<typeof record>;

export async function readProof(file: File, data: Analysis, phase: Proof["phase"], before?: Proof) {
  if (file.size > 65536) throw new Error("Choose a Groundwork JSON report under 64 KiB.");
  const parsed = record.safeParse(JSON.parse(await file.text()));
  if (!parsed.success) throw new Error("Use the JSON file from the Groundwork helper.");
  const run = parsed.data;
  if (run.phase !== phase || run.repo !== data.repo_url.slice("https://github.com/".length) ||
    run.base !== data.sha || run.issue !== data.issue?.number)
    throw new Error("Wrong phase, repository, issue or base revision. Check your test command.");
  if (run.branch !== "fix-" + run.issue) throw new Error("Run the check on branch fix-" + run.issue + ".");
  if (phase === "before") {
    if (run.head !== run.base || run.exitCode <= 0 || run.exitCode >= 126)
      throw new Error("Reproduce a test failure at the starting commit. Check the command and environment first.");
  } else {
    if (!before || JSON.stringify(run.command) !== JSON.stringify(before.command))
      throw new Error("Run the same regression command before and after the change.");
    if (!run.clean || run.exitCode !== 0 || run.base === run.head || !run.changed.length || before.diffSha256 === run.diffSha256)
      throw new Error("The after run needs a changed, clean commit and a successful test command.");
  }
  return run;
}
