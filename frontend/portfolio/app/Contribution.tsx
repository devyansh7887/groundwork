import { useMemo, useRef, useState } from "react";
import { ArrowRight, CheckCircle2, Download, ExternalLink } from "lucide-react";
import { guideFor } from "@/contribution";
import { checkSubmission } from "@/publicAnalysis";
import { Save, restore, stages } from "./Workspace";
import { FollowUp, Troubleshoot } from "./Support";
import { proofLabel, readProof, type Proof } from "@/proof";
import { permalink, type Analysis } from "@/snapshots";
import { PatchEditor } from "./PatchEditor";
import "./guide.css";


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

function Copy({ text, label }: { text: string; label: string }) {
  const [result, setResult] = useState("");
  return <button type="button" className="plain copy-command" onClick={async () => {
    try { await navigator.clipboard.writeText(text); setResult("Copied"); }
    catch { setResult("Select the text and copy manually"); }
  }}><span aria-live="polite">{result || label}</span></button>;
}

function Command({ text, label }: { text: string; label: string }) {
  return <div className="command"><pre tabIndex={0}>{text}</pre>
    <Copy key={text} label={label} text={text} /></div>;
}

type Draft = { title?: string; body?: string };
const quote = (value: string) => "'" + value.replaceAll("'", "'\"'\"'") + "'";

function Submit({ data, after, login, change, edits, edit }: {
  data: Analysis; after: Proof; login: string; change: string; edits: Draft; edit: (draft: Draft) => void;
}) {
  const [verified, setVerified] = useState(false);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const branch = "fix-" + data.issue!.number;
  const upstream = data.guide!.branch;
  const head = login + ":" + branch;
  const compare = data.repo_url + "/compare/" + encodeURIComponent(upstream) + "..." + head + "?expand=1";
  const title = edits.title ?? [...change.split("\n")[0]].slice(0,90).join("");
  const body = edits.body ?? "Related to #" + data.issue!.number + "\n\n## Change\n" + change +
    "\n\n## Local checks (self-reported)\n" + proofLabel(after) + "\nI reproduced the reported failure before the change. The same test command exited successfully on " +
    after.head + ".\n\n## Review\nChanged " + after.changed.length + " file(s). See the diff and CI results.";
  const complete = !!(title.trim() && body.trim());
  const command = "gh pr create --draft --repo=" + quote("github.com/" + repoName(data)) + " --base=" + quote(upstream) +
    " --head=" + quote(head) + " --title=" + quote(title.trim()) + " --body-file=./pull-request.md";
  return <>
    <h3>Prepare the pull request</h3>
    <p>Add the test command, observed behavior, remaining risks and credit for borrowed ideas. Follow the project’s PR template. Keep tokens, personal paths and raw logs out of your post.</p>
    <label>PR title<input type="text" maxLength={200} value={title} onChange={e=>edit({...edits,title:e.target.value})}/></label>
    <label>PR description (Markdown)<textarea rows={10} maxLength={60000} value={body} onChange={e=>edit({...edits,body:e.target.value})}/></label>
    {complete ? <div className="guide-links">
      <a href={download(body)} download="pull-request.md"><Download />Save PR draft</a>
      <Copy key={"title"+title} text={title.trim()} label="Copy title" />
      <Copy key={"body"+body} text={body} label="Copy description" />
    </div> : <p role="alert">Enter a title and description to finish your draft.</p>}
    <h3>Publish your branch to your fork</h3>
    <p>Authenticate Git only after you leave the disposable test environment. Use a trusted checkout of the same tested commit. Never put credentials in this page.</p>
    <p>Confirm that origin is your fork, review every file and check for secrets. Your push will be public. If HEAD changed, rerun the after check.</p>
    <pre tabIndex={0}>{'git remote -v\ngit log -1 --oneline'}</pre>
    <Command label="Copy push command" text={'git push -u origin ' + after.head + ':refs/heads/' + branch} />
    <button disabled={busy || !validLogin.test(login)} onClick={async () => {
      setBusy(true); setMessage(""); setVerified(false);
      try {
        await checkSubmission(data, login, after.head, AbortSignal.timeout(25000));
        setVerified(true);
      } catch (e) { setMessage((e as Error).message); }
      finally { setBusy(false); }
    }}>{busy ? "Checking GitHub…" : "Check published commit"}</button>
    {message && <p role="alert" className="error">{message}</p>}
    {verified && complete && <>
      <h3>Create your PR</h3>
      <p className="success">Fork branch matches the local report. <a href={compare} target="_blank" rel="noreferrer">Open GitHub comparison <ExternalLink /></a></p>
      <p>Review the diff from {head} into {upstream}. Choose Create pull request on GitHub and paste the title and description above, or use the terminal option below.</p>
      <details><summary>Create a draft with GitHub CLI</summary>
        <p>Save the latest draft as pull-request.md in a new, empty folder. Open Bash in that folder and check your account with gh auth status. Read the file before running this command.</p>
        <p className="caution">Running this command publishes a public draft. Check the branch again if it changed. Use only one submission method.</p>
        {/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u.test(title+upstream)
          ? <p>Use the GitHub comparison above. The title or branch contains invisible characters.</p>
          : <Command label="Copy draft PR command" text={command} />}
      </details>
      <p>Watch CI, respond to review and push follow-up commits to the same branch. Mark a draft ready for review when your checks pass.</p>
    </>}
  </>;
}

export function Contribution({ data }: { data: Analysis }) {
  const guide = useMemo(() => guideFor(data), [data]);
  const [resume] = useState(()=>restore(data.analysis_id));
  const [notes,setNotes] = useState(resume?.notes ?? "");
  const [pr,setPR] = useState(resume?.pr ?? "");
  const [testFile,setTestFile] = useState(resume?.testFile ?? "");
  const [starter,setStarter] = useState(resume?.starter ?? guide.scaffold);
  const [patches,setPatches] = useState<Record<string,string>>(resume?.patches ?? {});
  const [history,setHistory] = useState<Record<string,string>[]>(resume?.history ?? []);
  const [stage, setStage] = useState(resume?.stage ?? 0);
  const panel = useRef<HTMLElement>(null);
  function go(index: number) {
    setStage(index);
    panel.current?.scrollIntoView({ block: "start" });
    panel.current?.focus({ preventScroll: true });
  }
  const [login, setLogin] = useState(resume?.login ?? "");
  const [before, setBefore] = useState<Proof | undefined>(resume?.before);
  const [after, setAfter] = useState<Proof | undefined>(resume?.after);
  const [confirmed, setConfirmed] = useState(false);
  const [edits, edit] = useState<Draft>(resume?.edits ?? {});
  const [change, setChange] = useState(resume?.change ?? "");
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
  const structured = guide.tests[0]?.startsWith("python -m ");
  const validPath = /^[a-zA-Z0-9_][a-zA-Z0-9_./-]{0,239}$/.test(testFile) &&
    testFile.split("/").every(part=>part && part !== "." && part !== "..");
  const proofOption = structured ? "" : " --test-file " + testFile;
  const command = (phase: Proof["phase"]) => "python3 -I ../groundwork-check.py --repo " + repo + " --issue " + issue.number +
    " --base " + data.sha + " --phase " + phase + " --out ../" + phase + ".json" + proofOption + " -- " + (guide.tests[0] ?? "YOUR_TEST_COMMAND");
  const testPaths = guide.testPaths;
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
          {!practice && info.related.some(pr=>pr.open) && <p className="caution">Someone may already be working on this. Read the linked PR before starting. Offer a missing test or ask the author how you can help.</p>}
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
          {(practice || user) && <Command text={setup} label="Copy setup commands" />}
          <p>Run the commands from a fresh parent directory. The last command creates your branch. If the directory already exists, use a fresh location instead of overwriting your work.</p>
          {guide.steps.map(step => <p key={step}>{step}</p>)}
          <p><a href="/groundwork-check.py" download><Download />Download the test helper</a> and save it beside the {branch} folder. Inspect it first. Run the next commands from inside the folder.</p>
        </>}
        {stage === 2 && <>
          <h3>Make the bug happen first</h3>
          <p>{guide.reproduction}</p><h3>Expected behavior</h3><p>{guide.expected}</p>
          {practice && <p className="caution">This revision may already be fixed. A passing test here is useful evidence. Do not introduce a failure to unlock submission.</p>}
          <div className="tip"><h3>Adapt this starter test</h3>
            <p>Use the nearby tests to fill in the imports, input and expected result. This sketch has not run. Replace every placeholder before adding it to your project.</p>
            <label>Regression test sketch<textarea rows={7} spellCheck={false} value={starter} onChange={e=>setStarter(e.target.value)} /></label>
            <Copy text={starter} label="Copy test sketch" />
          </div>
          <details><summary>How to write the test</summary>
            <p>Open a nearby test and copy its setup into a new case. Give it a name describing the expected result. Call the affected function once with the smallest failing input, then assert the expected value. For a hang, set a timeout and assert the response arrives before it.</p>
            <p>Check that your new case actually runs. A missing dependency, syntax error or empty suite is a setup problem. Stop and fix that first.</p>
          </details>
          <p>Add a regression test that asserts the expected result. Stage new test files with git add, but leave the test uncommitted for this run. Choose a command that runs that test. Replace the example below if needed.</p>
          <div className="guide-links">{testPaths.map(link)}</div>
          <p>Run git add on the test file and git diff --cached to check that only the regression is staged. Keep the regression file unchanged for both runs. Put the fix in a separate file. For pytest, unittest or a Python script the helper collects evidence automatically.</p>
          <details><summary>Other test runners</summary><p>For a runner that produces JUnit XML, add <code>--junit ../results.xml</code> before the separator <code>--</code> and configure the test runner to write that file. Remove the --test-file option when using JUnit. Move the first XML aside after recording it and reuse the same runner arguments. Otherwise, use the file field below for command-only evidence. Confirm actual case results yourself.</p></details>
          {!structured && <label>Staged regression file path<input placeholder="tests/test_example.go" value={testFile}
            onChange={e=>{setTestFile(e.target.value);setBefore(undefined);setAfter(undefined);setConfirmed(false);setReviewed(false);edit({});}} /></label>}
          {structured || validPath ? <Command text={command("before")} label="Copy before command" /> :
            <p>Use the relative path of the test you changed. For the copy button use letters, numbers, slashes, dots, underscores and hyphens. No spaces or parent folders.</p>}
          <p>The helper runs your command locally. It records the commit, tracked changes, arguments and exit code. Avoid secrets. Use a new output filename for each retry.</p>
          <Report data={data} phase="before" accept={run => { setBefore(run); edit({}); setAfter(undefined); setConfirmed(false); setReviewed(false); }} />
          {before && <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} /> I saw the reported bug fail the test, and ruled out setup errors.</label>}
        </>}
        {stage === 3 && <PatchEditor data={data} history={history} save={setHistory} edits={patches}
          setEdits={next=>{setPatches(next);setAfter(undefined);setReviewed(false);}} />}
        {stage === 3 && <>
          <h3>What to change</h3><p>{guide.strategy}</p>
          <p>Read the caller and the tests before editing. Make one focused change. Keep the regression test and avoid unrelated formatting changes.</p>
          {guide.patch && <details><summary>Inspect the reporter’s proposed patch</summary>
            <p>Unverified code from the issue. Compare each hunk with the pinned source. This may differ from a merged fix. Credit the author and check permission to reuse it.</p>
            <pre tabIndex={0}>{guide.patch}</pre><a download="reporter.patch" href={download(guide.patch)}>Save proposed patch</a>
            <p>Check applicability without changing files from the checkout root.</p><pre tabIndex={0}>git apply --check ../reporter.patch</pre>
          </details>}
          <p>For the commit message, describe the behavior you corrected in one line. Reference #{issue.number} in the body. Mention any code or suggestions you adapted.</p>
          <label>Explain your change and why it works<textarea rows={3} value={change} onChange={e => { setChange(e.target.value); edit({}); }} placeholder="I changed … because …" /></label>
          <p>A hunk is one block of changes. Review each hunk. Stage any new test file explicitly with git add, then review the staged diff before committing.</p>
          <pre tabIndex={0}>{'git diff --check\ngit add -p\ngit diff --cached\ngit commit'}</pre>
        </>}
        {stage === 4 && <>
          <h3>Run the regression again</h3>
          <p>Use exactly the same test arguments after committing, including any changes you made to the example in step 3. A zero exit code only tells you the command succeeded. Check the output for missing or skipped tests.</p>
          {structured || validPath ? <Command text={command("after")} label="Copy after command" /> :
            <p>Use the same staged test path from step 3.</p>}
          {before ? <Report data={data} phase="after" before={before} accept={run => {edit({}); setAfter(run); setReviewed(false);}} /> :
            <p>Import the failing baseline in step 3 to compare results.</p>}
          {after && <p className="success">Local command exited 0 at {after.head.slice(0,8)} · {after.changed.length} changed files</p>}
          <h3>Check for side effects</h3><p>Run the project’s full required checks and review the final diff. Suggested commands depend on the detected toolchain.</p>
          <pre tabIndex={0}>{[...guide.tests, "git diff --check " + data.sha + " HEAD", "git status --short"].join("\n")}</pre>
          <label><input type="checkbox" checked={reviewed} onChange={e=>setReviewed(e.target.checked)} /> I verified the regression ran, the project’s required checks passed and I reviewed the diff.</label>
        </>}
        {stage === 5 && (practice ? <>
          <h3>Practice complete? Choose an open issue.</h3>
          <p>This issue is unavailable for a new PR. <a href={data.repo_url + "/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee"} target="_blank" rel="noreferrer">Find unassigned issues</a> and paste one into Groundwork.</p>
        </> : ready ? <Submit data={data} after={after} login={login} change={change.trim()} edits={edits} edit={edit}/> : <>
          <h3>Before you submit</h3><p>Complete the remaining steps. Your changes and test results stay on your machine.</p>
          {!permission && <button onClick={() => go(0)}>1. Check availability</button>}
          {!user && <button onClick={() => go(1)}>2. Identify your fork</button>}
          {!confirmed && <button onClick={() => go(2)}>3. Confirm a failing test</button>}
          {change.trim().length < 12 && <button onClick={() => go(3)}>4. Describe your change</button>}
          {(!after || !reviewed) && <button onClick={() => go(4)}>5. Verify the fix</button>}
        </>)}
        {stage >= 1 && stage <= 4 && <Troubleshoot />}
        {stage < 5 && <button className="primary" onClick={() => go(stage+1)}>Next · {stages[stage+1]} <ArrowRight /></button>}
      </div>
      <aside>
        {resume && <p>Resumed snapshot · {data.sha.slice(0,8)}. Reconfirm availability, failure and review before submitting.</p>}
        <h3>Is this a fit?</h3><p>{guide.difficulty}</p><p>{guide.skills.join(" · ")}</p>
        <p>{info.archived ? "Archived" : info.state} · {info.assignees.length ? "Assigned to " + info.assignees.join(", ") : "No assignee listed"}</p>
        <a target="_blank" rel="noreferrer" href={issueUrl}>Read the issue <ExternalLink /></a>
        {!info.timelineRead && <p>Related PR history may be incomplete.</p>}
        <h3>Local evidence</h3>
        <p>{before && <CheckCircle2 />} Before · {before ? "exit " + before.exitCode : "no report"}</p>
        <p>{after && <CheckCircle2 />} After · {after ? "exit 0" : "no report"}</p>
        <p>Self-reported on your machine. Only a separate CI run can show what passed on GitHub.</p>
        {before && <p>{proofLabel(before)}</p>}{after && <p>{proofLabel(after)}</p>}
        <label>Private notes<textarea rows={3} value={notes} onChange={e=>setNotes(e.target.value)} placeholder="What I tried, what to do next…" /></label>
        <Save resumed={!!resume} work={{data,stage,notes,login,change,pr,edits,patches,history,before,after,starter,testFile}} />
        <FollowUp key={after?.head} repo={repo} pr={pr} setPR={setPR} tested={after?.head} />
      </aside>
    </div>
  </section>;
}
