import { useState } from "react";
import { z } from "zod";
import { read } from "@/publicAnalysis";
import { revision } from "@/snapshots";

const errors: [RegExp,string][] = [
  [/module.?not.?found|cannot find (?:module|package)|no module named/i,"Your environment is missing a dependency. Check the project’s supported runtime, activate its environment and follow its test installation instructions. Run one existing test first."],
  [/no tests? (?:ran|found|collected)|collected 0|ran 0 tests|skipped/i,"Confirm your runner discovered the exact regression name. Check naming conventions, the test path and any skip conditions. A skipped test cannot prove the fix."],
  [/patch failed|patch does not apply|corrupt patch/i,"Compare git rev-parse HEAD with the starting commit in Set up. Inspect git diff for overlapping edits. If they overlap, copy the intended lines into your editor manually."],
  [/permission denied|authentication failed|403|non-fast-forward/i,"Check git remote -v and your signed-in account. Push only to your own fork. If the branch moved, fetch and review its commits before retrying. Avoid force pushing."],
  [/command not found|not recognized|no such file or directory/i,"Check the current directory and tool version. Run from the checkout root with the project environment active. The helper belongs one folder above it."],
  [/assertionerror|assertion failed|expected|assert /i,"Compare expected and actual values at the first failing assertion. Find the first project function above it in the trace. Repeat with just that case before editing."],
  [/timed? ?out|connection refused/i,"Check required services, port and test fixtures. Use a bounded timeout and run a known passing test against the same service."],
];
export function Troubleshoot() {
  const [text, set] = useState("");
  return <details><summary>Stuck? Interpret an error</summary>
    <label>Paste a short error without credentials<textarea rows={3} maxLength={4000} value={text} onChange={e=>set(e.target.value)} /></label>
    <p>This rule-based check stays in memory and is excluded from saved work.</p>
    {text && <p role="status" className="tip">{errors.find(([match])=>match.test(text))?.[1] ??
      "No familiar pattern found. Isolate the first failing command and compare it with the project’s CI setup. Ask maintainers with a minimal example and sanitized output."}</p>}
  </details>;
}

const pull = z.object({number:z.number(),state:z.string(),merged:z.boolean(),head:z.object({sha:z.string().regex(revision)})});
const checks = z.object({total_count:z.number(),check_runs:z.array(z.object({name:z.string(),conclusion:z.string().nullable()}))});
const reviews = z.array(z.object({state:z.string(),body:z.string().nullish(),commit_id:z.string().nullish()}));

async function follow(repo:string, number:string, tested?:string) {
  if (!/^[1-9]\d{0,9}$/.test(number)) throw new Error("Enter the PR number from this repository.");
  const base = "https://api.github.com/repos/"+repo;
  const signal = AbortSignal.timeout(20000);
  const load = async (path:string) => JSON.parse(await (await read(base+path,2<<20,signal)).text());
  const route = "/pulls/"+number;
  const info = pull.parse(await load(route));
  if (String(info.number)!==number) throw new Error("Unexpected PR number.");
  const sha = info.head.sha;
  const [ci,feedback] = await Promise.all([
    load("/commits/"+sha+"/check-runs?per_page=100").then(x=>checks.parse(x)).catch(()=>null),
    load(route+"/reviews?per_page=100").then(x=>reviews.parse(x)).catch(()=>null),
  ]);
  const count = ci?.check_runs.filter(c=>c.conclusion==="success").length ?? 0;
  const outstanding = ci?.check_runs.filter(c=>c.conclusion!=="success").slice(0,3) ?? [];
  const review = feedback?.filter(r=>r.commit_id===sha && r.state!=="DISMISSED").at(-1);
  return <>
    <p>{info.merged?"Merged":info.state==="closed"?"Closed":"Open"} · {sha.slice(0,8)}{tested && (sha===tested?" · matches local report":" · different from local report, retest")}</p>
    <p>{ci && ci.total_count ? count+" of "+ci.total_count+" GitHub checks succeeded. Showing up to 100 check runs." : "No check results available. Verify CI on GitHub."}</p>
    {outstanding.map((c,i)=><p key={i}>{c.name} · {c.conclusion ?? "pending"}</p>)}
    <p>{review ? "Review on this commit · "+review.state+" "+(review.body??"").slice(0,360) : "Check GitHub for inline feedback and older reviews."}</p>
    <a href={"https://github.com/"+repo+"/pull/"+number} target="_blank" rel="noreferrer">See full review and required checks</a>
    {info.state==="open" && <p>For each request, add a test or explain the tradeoff. Push the retested commit to the same branch and reply with the result. Wait for required checks before requesting review.</p>}
  </>;
}

export function FollowUp({repo,pr,setPR,tested}:{repo:string;pr:string;setPR:(s:string)=>void;tested?:string}) {
  const [busy,setBusy] = useState(false);
  const [result,show] = useState<React.ReactNode>();
  return <details><summary>Track a public PR</summary>
    <p>Look up a PR in {repo}. GitHub checks are separate from local results.</p>
    <label>PR number<input inputMode="numeric" disabled={busy} value={pr} onChange={e=>{show(null);setPR(e.target.value);}} /></label>
    <button disabled={busy} onClick={async()=>{
      setBusy(true); show(null);
      try { show(await follow(repo,pr,tested)); }
      catch(e) { show(<p role="alert">{e instanceof z.ZodError?"Could not verify this PR.":(e as Error).message}</p>); }
      finally { setBusy(false); }
    }}>{busy?"Reading GitHub…":"Check reviews and CI"}</button>
    {result}
  </details>;
}
