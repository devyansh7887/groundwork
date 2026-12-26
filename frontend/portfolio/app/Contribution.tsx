import { useMemo, useRef, useState } from "react";
import { ArrowRight, CheckCircle2, Download, ExternalLink } from "lucide-react";
import { guideFor } from "@/contribution";
import { checkSubmission } from "@/publicAnalysis";
import { readProof, type Proof } from "@/proof";
import { permalink, type Analysis } from "@/snapshots";
import "./guide.css";

const stages = ["Understand", "Set up", "Reproduce", "Make a fix", "Test", "Submit"];
const download = (text: string) => "data:text/plain;charset=utf-8," + encodeURIComponent(new TextDecoder().decode(new TextEncoder().encode(text)));
const repoName = (data: Analysis) => data.repo_url.slice("https://github.com/".length);
const validLogin = /^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}$/;

function Report({ data, before, phase, accept }: {
  data: Analysis; before?: Proof; phase: Proof["phase"]; accept: (report?: Proof) => void;
}) {
  const [error, setError] = useState("");
  return <div>
    <label className="proof">Import {phase} report
      <input type="file" accept=".json" onChange={async event => {
        const file = event.target.files?.[0];
        if (!file) return;
        event.target.value = "";
        accept(undefined);
        setError("");
        try { accept(await readProof(file, data, phase, before)); }
        catch (e) { setError(e instanceof SyntaxError ? "Choose a valid JSON report." : (e as Error).message); }
      }} />
    </label>
    {error && <p role="alert" className="error">{error}</p>}
  </div>;
}

function Submit({ data, after, login, change }: { data: Analysis; after: Proof; login: string; change: string }) {
  const [verified, setVerified] = useState(false);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const branch = "fix-" + data.issue!.number;
  const upstream = data.guide!.branch;
  const compare = data.repo_url + "/compare/" + encodeURIComponent(upstream) + "..." + login + ":" + branch + "?expand=1";
  const title = change.split("\n")[0].slice(0, 90);
  const body = "Related to #" + data.issue!.number + "\n\n## Change\n" + change +
    "\n\n## Local checks\nI reproduced the reported failure before the change. The same test command exited successfully on " +
    after.head + ".\n\n## Review\nChanged " + after.changed.length + " file(s). See the diff and CI results.";
  return <>
    <h3>Publish your branch to your fork</h3>
    <p>Authenticate Git only after you leave the disposable test environment. Use a trusted checkout of the same tested commit. Never put credentials in this page.</p>
    <p>Confirm that origin is your fork, review every file and check for secrets. Your push will be public. If HEAD changed, rerun the after check.</p>
    <pre tabIndex={0}>{'git remote -v\ngit log -1 --oneline\ngit push -u origin ' + after.head + ':refs/heads/' + branch}</pre>
    <h3>Prepare the pull request</h3>
    <p>Suggested title · {title}</p>
    <pre tabIndex={0}>{body}</pre>
    <a href={download(body)} download="pull-request.md"><Download />Save PR draft</a>
    <p>Add the test command, observed behavior, remaining risks and credit for borrowed ideas. Follow the project’s PR template. Keep tokens, personal paths and raw logs out of your post.</p>
    <button disabled={busy || !validLogin.test(login)} onClick={async () => {
      setBusy(true); setMessage(""); setVerified(false);
      try {
        await checkSubmission(data, login, after.head, AbortSignal.timeout(25000));
        setVerified(true);
      } catch (e) { setMessage((e as Error).message); }
      finally { setBusy(false); }
    }}>{busy ? "Checking GitHub…" : "Check published commit"}</button>
    {message && <p role="alert" className="error">{message}</p>}
    {verified && <p className="success">Fork branch matches the local report. <a href={compare} target="_blank" rel="noreferrer">Open GitHub comparison <ExternalLink /></a></p>}
    <p>On GitHub, verify the base is {upstream} and the head is {login}:{branch}. Read the diff, choose Create pull request, paste your edited draft and submit. Watch CI, respond to review and push follow-up commits to the same branch.</p>
  </>;
}

export function Contribution({ data }: { data: Analysis }) {
  const guide = useMemo(() => guideFor(data), [data]);
  const [stage, setStage] = useState(0);
  const panel = useRef<HTMLElement>(null);
  function go(index: number) {
    setStage(index);
    panel.current?.scrollIntoView({ block: "start" });
    panel.current?.focus({ preventScroll: true });
  }
  const [login, setLogin] = useState("");
  const [before, setBefore] = useState<Proof>();
  const [after, setAfter] = useState<Proof>();
  const [confirmed, setConfirmed] = useState(false);
  const [change, setChange] = useState("");
  const [permission, setPermission] = useState(false);
  const [reviewed, setReviewed] = useState(false);
  const issue = data.issue!, info = data.guide!;
  const repo = repoName(data), name = repo.split("/")[1], branch = "fix-" + issue.number;
  const practice = info.archived || info.state !== "open";
  const issueUrl = data.repo_url + "/issues/" + issue.number;
  const user = validLogin.test(login) && login.toLowerCase() !== repo.split("/")[0].toLowerCase();
  const clone = practice ? data.repo_url : "https://github.com/" + login + "/" + name;
  const setup = ["git clone " + clone + ".git " + branch, "cd " + branch,
    ...practice ? [] : ["git remote add upstream " + data.repo_url + ".git", "git fetch upstream"],
    "git switch -c " + branch + " " + data.sha].join("\n");
  const command = (phase: Proof["phase"]) => "python3 -I ../groundwork-check.py --repo " + repo + " --issue " + issue.number +
    " --base " + data.sha + " --phase " + phase + " --out ../" + phase + ".json -- " + (guide.tests[0] ?? "YOUR_TEST_COMMAND");
  const testPaths = [...new Set([...info.related.flatMap(pr => pr.mentions), ...info.paths])].filter(path => /(^|[/_.-])tests?([/_.-]|$)/i.test(path) &&
    path.startsWith(data.files[0].path.split("/").slice(0,-1).join("/"))).slice(0, 4);
  const link = (path: string) => <a key={path} href={data.repo_url + "/blob/" + data.sha + "/" + path.split("/").map(encodeURIComponent).join("/")} target="_blank" rel="noreferrer">{path}</a>;
  const ready = before && after && confirmed && permission && reviewed && change.trim().length >= 12 && user;
  const plan = [issueUrl, "Revision " + data.sha, guide.summary, "Investigate", guide.cause, ...data.files.slice(0,3).map(file => permalink(data,file)),
    "Setup", ...guide.steps, "Reproduce", guide.reproduction, "Expected", guide.expected, "Proposed approach", guide.strategy,
    "Suggested checks (review before running)", ...guide.tests, "Your notes", change].join("\n\n");
  return <section ref={panel} tabIndex={-1} className="contribution" aria-label="Contribution guide">
    <div className="guide-head">
      <div><p className="eyebrow">Contribution guide · #{issue.number}</p>
        <h2>{practice ? "Practice on a " + (info.state === "closed" ? "closed issue" : "read-only issue") : "Plan your contribution"}</h2></div>
      <a download={"guide-" + issue.number + ".txt"} href={download(plan)}><Download />Save guide</a>
    </div>
    <div className="stages" role="group" aria-label="Contribution steps">
      {stages.map((label, i) => <button key={label} aria-current={stage === i ? "step" : undefined} onClick={() => go(i)}>{i+1}. {label}</button>)}
    </div>
    <div className="guide-body">
      <div className="lesson">
        {stage === 0 && <>
          <h3>What went wrong?</h3><p>{guide.summary}</p>
          <h3>Where to start</h3><p>{guide.cause}</p>
          <p>Inspect <button className="plain source-jump" onClick={() => document.querySelector(".review")?.scrollIntoView()}>{data.files[0].path}</button> below. The ranking suggests a starting point. A source match only confirms the file contents.</p>
          {info.related.map(pr => <div key={pr.number}><p><a target="_blank" rel="noreferrer" href={data.repo_url + "/pull/" + pr.number}>{pr.merged ? "Merged" : pr.open ? "Open" : "Closed"} PR #{pr.number} · {pr.title}</a></p>
            {pr.mentions.length > 0 && <details><summary>Files mentioned in PR #{pr.number}</summary>
              <p>Follow the implementation into its tests. These links open the current pinned files.</p>
              <div className="guide-links">{pr.mentions.map(link)}</div></details>}</div>)}
          {practice ? <p className="caution">Do not submit a duplicate. Compare the report with the current code and any linked fix. Use an open issue for a new contribution.</p> :
            <label><input type="checkbox" checked={permission} onChange={e => setPermission(e.target.checked)} /> I checked the discussion and related PRs and confirmed this work is available.</label>}
        </>}
        {stage === 1 && <>
          <h3>{practice ? "Create a practice checkout" : "Make your own working copy"}</h3>
          <p>A fork is a copy under your GitHub account. A branch keeps your changes separate. The long commit ID below selects the version you are reviewing.</p>
          <p>Use Git and Python 3.10+ in a disposable environment without credentials. Read the project rules and inspect all scripts before running them.</p>
          <div className="guide-links">{guide.docs.map(link)}</div>
          {!practice && <><p><a href={data.repo_url + "/fork"} target="_blank" rel="noreferrer">Fork on GitHub <ExternalLink /></a> to your personal account. Keep the original repository name.</p>
            <label>GitHub username<input type="text" autoComplete="off" value={login} placeholder="Your username" onChange={e => setLogin(e.target.value.trim())}/></label></>}
          {(practice || user) && <pre tabIndex={0}>{setup}</pre>}
          <p>Run the commands from a fresh parent directory. The last command creates your branch. If the directory already exists, use a fresh location instead of overwriting your work.</p>
          {guide.steps.map(step => <p key={step}>{step}</p>)}
          <p><a href="/groundwork-check.py" download><Download />Download the test helper</a> and save it beside the {branch} folder. Inspect it first. Run the next commands from inside the folder.</p>
        </>}
        {stage === 2 && <>
          <h3>Make the bug happen first</h3>
          <p>{guide.reproduction}</p><h3>Expected behavior</h3><p>{guide.expected}</p>
          {practice && <p className="caution">This revision may already be fixed. A passing test here is useful evidence. Do not introduce a failure to unlock submission.</p>}
          <details><summary>How to write the test</summary>
            <p>Open a nearby test and copy its setup into a new case. Give it a name describing the expected result. Call the affected function once with the smallest failing input, then assert the expected value. For a hang, set a timeout and assert the response arrives before it.</p>
            <p>Check that your new case actually runs. A missing dependency, syntax error or empty suite is a setup problem. Stop and fix that first.</p>
          </details>
          <p>Add a regression test that asserts the expected result. Stage new test files with git add, but leave the test uncommitted for this run. Choose a command that runs that test. Replace the example below if needed.</p>
          <div className="guide-links">{testPaths.map(link)}</div>
          <pre tabIndex={0}>{command("before")}</pre>
          <p>The helper runs your command locally. It records the commit, tracked changes, arguments and exit code. Avoid secrets. Use a new output filename for each retry.</p>
          <Report data={data} phase="before" accept={run => { setBefore(run); setAfter(undefined); setConfirmed(false); }} />
          {before && <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} /> I saw the reported bug fail the test, and ruled out setup errors.</label>}
        </>}
        {stage === 3 && <>
          <h3>What to change</h3><p>{guide.strategy}</p>
          <p>Read the caller and the tests before editing. Make one focused change. Keep the regression test and avoid unrelated formatting changes.</p>
          {guide.patch && <details><summary>Inspect the reporter’s proposed patch</summary>
            <p>Unverified code from the issue. Compare each hunk with the pinned source. This may differ from a merged fix. Credit the author and check permission to reuse it.</p>
            <pre tabIndex={0}>{guide.patch}</pre><a download="reporter.patch" href={download(guide.patch)}>Save proposed patch</a>
            <p>Check applicability without changing files from the checkout root.</p><pre tabIndex={0}>git apply --check ../reporter.patch</pre>
          </details>}
          <p>For the commit message, describe the behavior you corrected in one line. Reference #{issue.number} in the body. Mention any code or suggestions you adapted.</p>
          <label>Explain your change and why it works<textarea rows={3} value={change} onChange={e => setChange(e.target.value)} placeholder="I changed … because …" /></label>
          <p>A hunk is one block of changes. Review each hunk. Stage any new test file explicitly with git add, then review the staged diff before committing.</p>
          <pre tabIndex={0}>{'git diff --check\ngit add -p\ngit diff --cached\ngit commit'}</pre>
        </>}
        {stage === 4 && <>
          <h3>Run the regression again</h3>
          <p>Use the same command after committing. A zero exit code only tells you the command succeeded. Check the output for missing or skipped tests.</p>
          <pre tabIndex={0}>{command("after")}</pre>
          {before ? <Report data={data} phase="after" before={before} accept={run => {setAfter(run); setReviewed(false);}} /> :
            <p>Import the failing baseline in step 3 to compare results.</p>}
          {after && <p className="success">Local command exited 0 at {after.head.slice(0,8)} · {after.changed.length} changed files</p>}
          <h3>Check for side effects</h3><p>Run the project’s full required checks and review the final diff. Suggested commands depend on the detected toolchain.</p>
          <pre tabIndex={0}>{[...guide.tests, "git diff --check " + data.sha + " HEAD", "git status --short"].join("\n")}</pre>
          <label><input type="checkbox" checked={reviewed} onChange={e=>setReviewed(e.target.checked)} /> I verified the regression ran, the project’s required checks passed and I reviewed the diff.</label>
        </>}
        {stage === 5 && (practice ? <>
          <h3>Practice complete? Choose an open issue.</h3>
          <p>This issue is unavailable for a new PR. <a href={data.repo_url + "/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee"} target="_blank" rel="noreferrer">Find unassigned issues</a> and paste one into Groundwork.</p>
        </> : ready ? <Submit data={data} after={after} login={login} change={change.trim()}/> : <>
          <h3>Before you submit</h3><p>Complete the remaining steps. Your changes and test results stay on your machine.</p>
          {!permission && <button onClick={() => go(0)}>1. Check availability</button>}
          {!user && <button onClick={() => go(1)}>2. Identify your fork</button>}
          {!confirmed && <button onClick={() => go(2)}>3. Confirm a failing test</button>}
          {change.trim().length < 12 && <button onClick={() => go(3)}>4. Describe your change</button>}
          {(!after || !reviewed) && <button onClick={() => go(4)}>5. Verify the fix</button>}
        </>)}
        {stage < 5 && <button className="primary" onClick={() => go(stage+1)}>Next · {stages[stage+1]} <ArrowRight /></button>}
      </div>
      <aside>
        <h3>Is this a fit?</h3><p>{guide.difficulty}</p><p>{guide.skills.join(" · ")}</p>
        <p>{info.archived ? "Archived" : info.state} · {info.assignees.length ? "Assigned to " + info.assignees.join(", ") : "No assignee listed"}</p>
        <a target="_blank" rel="noreferrer" href={issueUrl}>Read the issue <ExternalLink /></a>
        {!info.timelineRead && <p>Related PR history may be incomplete.</p>}
        <h3>Local evidence</h3>
        <p>{before && <CheckCircle2 />} Before · {before ? "exit " + before.exitCode : "no report"}</p>
        <p>{after && <CheckCircle2 />} After · {after ? "exit 0" : "no report"}</p>
        <p>Imported reports are self-reported. Refreshing or leaving this analysis clears your progress.</p>
      </aside>
    </div>
  </section>;
}
