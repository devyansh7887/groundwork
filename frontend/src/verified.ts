import { analysis, draft } from "@/snapshots";
import { verifiedReplay as run } from "@/benchmark.json";
import { files, diff } from "@/xarray.json";

const [repo, number] = run.issue.split("/issues/");
const pass = (name: string, reason: string) => ({ name, reason, status: "pass", ms: null });

export const xarray = {
  analysis: analysis.parse({
    analysis_id: "xarray", repo_url: repo, sha: run.sha, revision: run.sha,
    from_cache: false, provider: false, warnings: [], edges: [], checks: [], arm: "hybrid",
    issue: {
      number: Number(number), title: "Merged attributes still point to the first dataset",
      body: "Merge two datasets with combine_attrs='override'. Editing the merged attributes also changes the first input. The report expects independent dictionaries.",
    },
    files: files.map((file, i) => ({
      ...file, symbol: i === 0 ? "merge_attrs" : "", status: "observed",
      reason: "Hybrid ranking · Result " + (i + 1) + " of 8",
      detail: "Recorded at revision " + run.sha.slice(0, 8) + " before the fix.",
    })),
    summary: "Returning the original dictionary lets the merged result change the input. A shallow copy gives the result its own dictionary. Objects nested inside it can still be shared.",
  }),
  draft: draft.parse({
    draft_id: "recorded", sha: run.sha, tokens: run.tokens, diff,
    attempts: [{
      diff, error: null, applies: true, model_s: run.modelSeconds,
      citations: [{ ...run.citation, kind: "excerpt", status: "observed" }],
    }],
    checks: [
      pass("Source matched", "The edited line matches the recorded source at the pinned commit."),
      pass("Patch applied", "Git applied the model diff and the resulting bytes matched the proposed edit."),
      pass("Bug reproduced", "The regression failed on the original checkout. All " + run.preserved + " preservation tests passed."),
      pass("Reference passed", "The accepted change passed all " + run.total + " selected tests in an isolated VM."),
      pass("Regression fixed", "The previously failing regression passed with the model patch in a separate VM."),
      pass("Behavior preserved", "All " + run.preserved + " preservation tests passed again. The full repository suite was outside this check."),
    ],
  }),
};
