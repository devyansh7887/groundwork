import { ArrowUpRight, ChevronDown, FileDiff } from "lucide-react";
import { useState } from "react";
import { arms, cases, heldout, retrieval, models, totals, repairs, failedReplay as failure, verifiedReplay, pytest } from "@/benchmark.json";
import { navigate } from "@/navigation";

const [keyword, lexical, graph] = arms;
const { count, repos, graphVsLexical: pair, method } = retrieval;
const assignments = count * arms.length;
const applied = arms.reduce((n, arm) => n + arm.apply, 0);
const overlaps = arms.reduce((n, arm) => n + arm.line, 0);
const confirmed = arms.reduce((n, arm) => n + arm.confirmed, 0);
const pending = arms.reduce((n, arm) => n + arm.unknown, 0);
const tokens = arms.reduce((n, arm) => n + arm.tokens, 0);
const fees = arms.reduce((n, arm) => n + arm.usd, 0);
const points = (value: number) => (value > 0 ? "+" : "") + (100 * value).toFixed(1);

const originalFailures = [
  { issue: "psf/requests/issues/1723", label: "Ranking miss", detail: "The sample included requests/sessions.py. All three methods put other files ahead of it." },
  { issue: "pylint-dev/pylint/issues/6471", label: "Sampling miss", detail: "Neither target under pylint/lint/ entered the sample. No ranker could recover those files." },
  { issue: "pytest-dev/pytest/issues/7126", label: "Graph regression", detail: "Lexical ranking placed setuponly.py second. Graph expansion pushed it out of the top three." },
];

function issueLabel(url: string) {
  return url.replace("https://github.com/", "").replace("/issues/", " #");
}

const freshFailures = [
  { issue: "pytest-dev/pytest/issues/7322", label: "Rank dropped", detail: "The first accepted file ranked first with lexical search and sixth with hybrid ranking. A top-three review would miss it." },
  { issue: "sphinx-doc/sphinx/issues/6640", label: "Sampling miss", detail: "Lexical search found a target first. The new sample excluded every target, so hybrid ranking could never find one." },
  { issue: "pydata/xarray/issues/6538", label: "Near miss", detail: "Hybrid ranking moved the first accepted file from sixth to fourth, just outside the three displayed results." },
];

function CaseBrowser({ original = false }: { original?: boolean }) {
  const issues = original ? cases : heldout.cases;
  const labels = original ? arms.map(arm => arm.name) : ["Keyword", "Lexical", "Hybrid"];
  const failures = original ? originalFailures : freshFailures;
  const [selected, select] = useState(issues[0].issue);
  const row = issues.find(item => item.issue === selected)!;
  const repo = selected.split("/issues/")[0];
  const failure = failures.find(item => selected === "https://github.com/" + item.issue);
  return <section className="cases">
    <h2>Where retrieval failed</h2>
    <div role="group" aria-label="Failure examples" className="failure-examples">
      {failures.map(item => <button key={item.issue} aria-pressed={item === failure}
        onClick={() => select("https://github.com/" + item.issue)}>{item.label}</button>)}
    </div>
    <div className="case-controls">
      <label>Inspect any issue
        <select onChange={event => select(event.currentTarget.value)} value={selected}>
          {issues.map(item => <option key={item.issue} value={item.issue}>{issueLabel(item.issue)}</option>)}
        </select>
      </label>
      <a href={selected} target="_blank" rel="noreferrer">Issue<ArrowUpRight /></a>
      <a href={row.pull} target="_blank" rel="noreferrer">Accepted change<ArrowUpRight /></a>
    </div>
    <p aria-live="polite">{failure?.detail ?? (original ? (row.sampled
      ? "The sample included an accepted file. Compare the three rankings below."
      : "The sample excluded every accepted file.") : (row.sampled
      ? "The hybrid sample included a target. Compare the first three results below."
      : "The hybrid sample excluded every accepted file."))}</p>
    <div className="rankings">
      {row.results.map((result, index) => <div key={index}>
        <h3>{labels[index]}<span className={result.hit ? "pass" : "fail"}>{result.hit ? "Hit" : "Miss"}</span></h3>
        <ol>{result.files.map(path => <li key={path}><a href={repo + "/blob/" + row.revision + "/" + path.split("/").map(encodeURIComponent).join("/")}
          target="_blank" rel="noreferrer">{path.split("/").map((part, i) => <span key={i}>{i > 0 && <>/<wbr /></>}{part}</span>)}</a></li>)}</ol>
      </div>)}
    </div>
  </section>;
}

function OriginalBenchmark() {
  return <>
    <p className="eyebrow">Historical benchmark · {count} Python issues · <span>{repos} repositories</span></p>
    <h1>Did we find the file that changed?</h1>
    <p className="lede">Lexical ranking found an accepted file in the first three results on {lexical.hits} issues. Keyword search found one on {keyword.hits}. Graph expansion found {graph.hits}, a net gain of {graph.hits - lexical.hits} over lexical ranking.</p>
    <div className="comparison">
      <section>
        <h2>Top-three file hits</h2>
        {arms.map(arm => <div key={arm.name} className="bar">
          <span>{arm.name}</span>
          <div aria-hidden="true"><i style={{ width: (100 * arm.hits / count) + "%" }} /></div>
          <strong>{arm.hits}/{count}</strong>
        </div>)}
        <p>Graph vs. lexical had {pair.wins} wins, {pair.losses} loss and {pair.ties} ties. The paired 95% interval spans {points(pair.ci95[0])} to {points(pair.ci95[1])} percentage points. The advantage is inconclusive.</p>
      </section>
      <section>
        <h2>Did the excerpt show the edit?</h2>
        <p>All {lexical.quotes} lexical excerpts matched the archive. Only {lexical.visible} of {lexical.changed} changed lines appeared in them. A precise citation can still miss the bug.</p>
        <table>
          <thead><tr><th scope="col">Method</th><th scope="col">Lines seen</th><th scope="col">Median</th></tr></thead>
          <tbody>{arms.map(arm => <tr key={arm.name}>
            <th scope="row">{arm.name}</th><td>{arm.visible}/{arm.changed}</td><td>{Math.round(1000 * arm.rankP50)} ms</td>
          </tr>)}</tbody>
        </table>
      </section>
    </div>
    <details className="method">
      <summary>Method and limitations<ChevronDown /></summary>
      <p>One run per issue and method. Each used the same sampled pre-fix files. An accepted Python file entered the sample for {lexical.sampled}/{count} issues. A hit means at least one of the first three distinct paths appeared in the accepted Python change. Other solutions may exist.</p>
      <p>Keyword search is the baseline. Lexical ranking adds symbol and issue signals. The graph adds static links between files. Times include sampling, mapping and ranking a local snapshot, excluding download and inference.</p>
      <p>Count unique old lines deleted or replaced in accepted Python changes. Insertions have no old lines. Large diffs weigh more. The interval resamples issues {method.draws.toLocaleString("en-US")} times with replacement, seed {method.seed}. Few repositories and nonrandom selection limit generalization.</p>
    </details>
    <CaseBrowser original />
    <section className="diagnostic">
      <p className="eyebrow">Separate development replay · Qwen2.5-Coder 1.5B · Q4_K_M</p>
      <h2>How many patches applied?</h2>
      <p>We revisited the same {count} issues with a local model. Git accepted a patch in {applied} of {assignments} runs. Only {overlaps} edits touched an original line changed in the reference patch. This run had {confirmed} confirmed fixes and {pending} untested patches.</p>
      <table>
        <thead><tr><th scope="col">Method</th><th scope="col">Applied</th><th scope="col">Same line</th><th scope="col">Median</th></tr></thead>
        <tbody>{arms.map(arm => <tr key={arm.name}>
          <th scope="row">{arm.name}</th><td>{arm.apply}/{count}</td><td>{arm.line}/{count}</td><td>{arm.p50.toFixed(2)} s</td>
        </tr>)}</tbody>
      </table>
      <p>Groundwork revision dfa4755. The keyword baseline had one attempt. Other methods allowed one correction. Times include retrieval, generation and local patch checks. {tokens.toLocaleString("en-US")} tokens cost ${fees} in provider fees. Cost per fix is unknown.</p>
      <p>24 December 2026 follow-up · The pytest replay passed all {pytest.total} selected tests in an isolated VM. Before the patch, {pytest.preserved} passed. The accepted change also passed all {pytest.total}.</p>
      <button className="plain" onClick={() => navigate("recording/0/code/diff")}><FileDiff />Inspect the pytest draft</button>
    </section>
  </>;
}

function FreshBenchmark() {
  const { count, repos, pair, methods } = heldout;
  const [keyword, lexical, hybrid] = ["keyword", "lexical", "hybrid"].map(key => methods.find(arm => arm.key === key)!);
  const featured = [keyword, lexical, hybrid];
  return <>
    <p className="eyebrow">Held-out benchmark · {count} Python issues · <span>{repos} repositories</span></p>
    <h1>Did we find the file that changed?</h1>
    <p className="lede">The new sample included an accepted file for {hybrid.sampled}/{count} issues, up from {lexical.sampled}/{count}. Hybrid ranking placed one in the top three for {hybrid.hits}/{count} issues. Only {hybrid.line} of {hybrid.eligible} eligible issues showed a changed line in the first three excerpts.</p>
    <div className="comparison">
      <section>
        <h2>Top-three file hits</h2>
        {featured.map(arm => <div key={arm.name} className="bar">
          <span>{arm.name}</span>
          <div aria-hidden="true"><i style={{ width: (100 * arm.hits / count) + "%" }} /></div>
          <strong>{arm.hits}/{count}</strong>
        </div>)}
        <p>Hybrid vs. lexical had {pair.wins} wins, {pair.losses} losses and {pair.ties} ties. The paired 95% interval spans {points(pair.ci95[0])} to {points(pair.ci95[1])} percentage points. The advantage is inconclusive.</p>
      </section>
      <section>
        <h2>Did the excerpt show the edit?</h2>
        <p>Hybrid excerpts showed {hybrid.visible} of {hybrid.changed} changed lines. They matched {hybrid.matched} of {hybrid.changedFunctions} changed functions. The table counts issues with at least one match.</p>
        <table>
          <thead><tr><th scope="col">Method</th><th scope="col">Function</th><th scope="col">Line</th><th scope="col">Median</th></tr></thead>
          <tbody>{featured.map(arm => <tr key={arm.key}>
            <th scope="row">{arm.name}</th><td>{arm.fn}/{arm.functions}</td><td>{arm.line}/{arm.eligible}</td><td>{arm.median} ms</td>
          </tr>)}</tbody>
        </table>
      </section>
    </div>
    <details className="method">
      <summary>All seven methods and limitations<ChevronDown /></summary>
      <p>We held these public SWE-bench Verified issues out of development. Repositories overlap with the earlier study. Training data overlap is unknown. No model call or execution test contributes to these rankings.</p>
      <p>Each method ran once per issue. A hit means at least one accepted Python path appeared in the first one, three or five results. Hybrid ranking uses issue titles, symbol matches and nearby code with a new sampling strategy. The new sample fell short of the 95% target.</p>
      {[false, true].map(improved => <table key={String(improved)}>
        <caption>{improved ? "New sampling" : "Original sampling"}</caption>
        <thead><tr><th scope="col">Method</th><th scope="col">Top 1</th><th scope="col">Top 3</th><th scope="col">Top 5</th><th scope="col">p95</th></tr></thead>
        <tbody>{methods.filter(arm => arm.improved === improved).map(arm => <tr key={arm.key}>
          <th scope="row">{arm.name}</th><td>{arm.first}/{count}</td><td>{arm.hits}/{count}</td><td>{arm.fifth}/{count}</td><td>{arm.p95} ms</td>
        </tr>)}</tbody>
      </table>)}
      <p>Function hits require a window midpoint inside a changed function. Line hits require an excerpt to contain a changed pre-fix line. Both use only the first three excerpts. Denominators exclude issues with no eligible function or old line. Hybrid quoted {hybrid.quotes} excerpts exactly. {hybrid.observed} supported an observed claim.</p>
      <p>These frozen measures use the original patch coordinates. A later audit aligned patch text with the archived source. Hybrid then matched 3 of 49 changed functions and showed 8 of 113 changed lines on the same issues.</p>
      <p>Timings cover sampling, mapping, ranking and checks on local source. The interval uses 10,000 paired bootstrap draws by issue. Small samples and clustered repositories limit generalization.</p>
    </details>
    <section className="diagnostic">
      <p className="eyebrow">Qwen2.5-Coder · Q4_K_M · {count} paired issues</p>
      <h2>Which patches passed independent tests?</h2>
      <p>Both models used the same source, hybrid ranking and two-call limit. We continued the first five pairs with {count - models[0].count} more after reviewing retrieval results. This was not a new blind evaluation.</p>
      <table aria-label="Outcomes by model">
        <thead><tr><th scope="col">Model</th><th scope="col">Edits</th><th scope="col">Applied</th><th scope="col">Verified</th><th scope="col">Failed</th><th scope="col">Unknown</th></tr></thead>
        <tbody>{totals.map(m => <tr key={m.model}>
          <th scope="row">{m.model}</th><td>{m.edited}</td><td>{m.applied}</td><td>{m.verified}</td><td>{m.failed}</td><td>{m.unknown}</td>
        </tr>)}</tbody>
      </table>
      <p>Edits count issues with a proposed edit. Applied drafts passed static checks and Git application. A verified patch fixed the reproduced bug and preserved existing behavior on all selected tests. Incomplete or unreliable checks remain unknown.</p>
      <details className="method">
        <summary>Compare cohorts, latency and tokens<ChevronDown /></summary>
        <table>
          <caption>First five pairs</caption>
          <thead><tr><th scope="col">Model</th><th scope="col">Applied</th><th scope="col">Verified</th><th scope="col">Median</th><th scope="col">Tokens</th></tr></thead>
          <tbody>{models.map(m => <tr key={m.model}>
            <th scope="row">{m.model}</th><td>{m.applied}/{m.count}</td><td>{m.verified}/{m.count}</td>
            <td>{m.median.toFixed(2)} s</td><td>{m.tokens.toLocaleString("en-US")}</td>
          </tr>)}</tbody>
        </table>
        <table>
          <caption>Remaining pairs</caption>
          <thead><tr><th scope="col">Model</th><th scope="col">Applied</th><th scope="col">Verified</th><th scope="col">Tokens</th></tr></thead>
          <tbody>{totals.map((m,i) => <tr key={m.model}>
            <th scope="row">{m.model}</th><td>{m.applied-models[i].applied}/{m.count-models[i].count}</td><td>{m.verified-models[i].verified}/{m.count-models[i].count}</td>
            <td>{(m.tokens-models[i].tokens).toLocaleString("en-US")}</td>
          </tr>)}</tbody>
        </table>
        <table>
          <caption>All pairs</caption>
          <thead><tr><th scope="col">Model</th><th scope="col">Median</th><th scope="col">Tokens</th><th scope="col">RSS</th><th scope="col">API fees</th></tr></thead>
          <tbody>{totals.map(m => <tr key={m.model}>
            <th scope="row">{m.model}</th><td>{m.median.toFixed(2)} s</td><td>{m.tokens.toLocaleString("en-US")}</td><td>{m.rss.toFixed(0)} MiB</td><td>${m.usd}</td>
          </tr>)}</tbody>
        </table>
        <p>Median issue time includes local preparation and patch checks. Sampled peak server RSS may miss memory spikes and GPU allocations. Hardware and power costs are unknown.</p>
      </details>
      <h3>Verified repairs</h3>
      <p>For xarray #4627, the original code passed {verifiedReplay.preserved}/{verifiedReplay.total} tests. The accepted change and 7B patch each passed {verifiedReplay.total}/{verifiedReplay.total} in isolated VMs.</p>
      {repairs.map(r => <p key={r.model + r.issue}>For <a href={r.issue} target="_blank" rel="noreferrer">{issueLabel(r.issue)}</a>, the original passed {r.pass}/{r.total}. The accepted change and {r.model} patch each passed {r.total}/{r.total}.</p>)}
      <button className="plain" onClick={() => navigate("xarray/0/code/diff")}><FileDiff />Inspect the xarray fix</button>
      <h3>A patch that applied but failed</h3>
      <p>For <a href={failure.issue} target="_blank" rel="noreferrer">{issueLabel(failure.issue)}</a>, {failure.model} edited <code>{failure.file}</code>. The accepted change passed all {failure.fail + failure.pass} tests. The model patch still failed {failure.missed} of {failure.fail} regression checks and passed {failure.preserved}/{failure.pass} preservation checks.</p>
    </section>
    <CaseBrowser />
  </>;
}

export function Benchmark({ original }: { original: boolean }) {
  return <article className="benchmark">
    <div className="failure-examples cohorts" role="group" aria-label="Benchmark cohort">
      <button aria-pressed={!original} onClick={() => navigate("benchmark")}>Held-out</button>
      <button aria-pressed={original} onClick={() => navigate("benchmark/1")}>Historical</button>
    </div>
    {original ? <OriginalBenchmark /> : <FreshBenchmark />}
  </article>;
}
