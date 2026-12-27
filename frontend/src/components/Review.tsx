import { useEffect, useRef, useState } from "react";
import {
  ArrowRight, ArrowUpRight, CheckCircle2, ChevronDown, CircleAlert,
  CircleDashed, CircleX, FileCode2, FileText, GitCommitHorizontal, GitFork,
  ListChecks, LockKeyhole, RefreshCw, Search, Tag,
} from "lucide-react";
import { xarray } from "@/verified";
import { example, recording, type Analysis, type Draft } from "@/snapshots";
import type { Answer, RequestInput } from "@/api";
import { navigate, type Route } from "@/navigation";
import { Editor, Excerpt } from "./Editor";

type Props = {
  snapshot: Analysis;
  route: Route;
  live?: Pick<typeof import("@/api"), "downloadUrl" | "ask" | "describe" | "generate"> & {
    refresh: (input: RequestInput) => void;
  };
};

const outcomes = {
  pass: [CheckCircle2, "Pass"],
  fail: [CircleX, "Fail"],
  not_run: [CircleDashed, "Not run"],
  unavailable: [LockKeyhole, "Unavailable"],
} as const;

function Checks({ manual, checks }: { manual: boolean; checks: Analysis["checks"] }) {
  return <>
    <h2><ListChecks />Checks</h2>
    {checks.map(({ name, status, reason, ms }, i) => {
      const [Icon, text] = outcomes[status];
      return <details key={i} className="check">
        <summary><Icon className={status} /><span>{name}</span><strong className={status}>{text}</strong><ChevronDown /></summary>
        <p>{reason}{ms !== null && <small> · {ms} ms</small>}</p>
      </details>;
    })}
    {!checks.length && <p>No checks reported.</p>}
    {manual && <>
      <h3>Source checks</h3>
      <details className="check">
        <summary><CheckCircle2 className="pass" /> <span>File digests</span><strong className="pass">Pass</strong><ChevronDown /></summary>
        <p>All three files match their pinned SHA-256 digests.</p>
      </details>
      <details className="check" open>
        <summary><CircleX className="fail" /><span>Delete flag used</span><strong className="fail">Fail</strong><ChevronDown /></summary>
        <p>The body of <code>close</code> never reads <code>delete</code> on lines 467–471.</p>
      </details>
    </>}
    {!manual && checks.some(c => c.status === "unavailable") && <p className="fine">Unavailable checks cannot establish a fix.</p>}
  </>;
}

function useTask<T>(describe?: (error: unknown) => string) {
  const [result, setResult] = useState<T>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const current = useRef<AbortController | null>(null);
  useEffect(() => () => current.current?.abort(), []);
  async function start(operation: (signal: AbortSignal) => Promise<T>) {
    current.current?.abort();
    const task = new AbortController();
    current.current = task;
    setBusy(true);
    setResult(undefined);
    setError("");
    try {
      const result = await operation(AbortSignal.any([task.signal, AbortSignal.timeout(90_000)]));
      if (!task.signal.aborted) setResult(result);
    } catch (error) {
      if (!task.signal.aborted) setError(describe?.(error) ?? "Request failed.");
    } finally {
      if (!task.signal.aborted) setBusy(false);
    }
  }
  function cancel() {
    current.current?.abort();
    setBusy(false);
    setError("Request cancelled.");
  }
  return { result, error, busy, start, cancel };
}

function SourceTools({ snapshot, live }: Required<Pick<Props, "snapshot" | "live">>) {
  const lookup = useTask<Answer>(live.describe);
  return <div className="tools">
    <details>
      <summary><Search />Ask about this snapshot<ChevronDown /></summary>
      <form onSubmit={event => {
        event.preventDefault();
        const question = String(new FormData(event.currentTarget).get("question")).trim();
        if (question) lookup.start(signal => live.ask(snapshot, question, signal));
      }}>
        <input aria-label="Source question" placeholder="Where is the file opened?" name="question" required maxLength={500} />
        <button className="primary" disabled={lookup.busy}>{lookup.busy ? "Searching…" : "Find evidence"}</button>
        {lookup.busy && <button type="button" onClick={lookup.cancel}>Cancel</button>}
      </form>
      {lookup.error && <p role="alert" className="error">{lookup.error}</p>}
      {lookup.result && <>
        <p>{lookup.result.answer}</p>
        {lookup.result.files.map((file, i) => <details key={i}>
          <summary>{file.path} · L{file.start}–{file.end}<ChevronDown /></summary>
          <Excerpt file={file} snapshot={snapshot} />
        </details>)}
      </>}
    </details>
    {snapshot.excluded && Object.keys(snapshot.excluded).length > 0 && <details>
      <summary><FileText />Excluded files<ChevronDown /></summary>
      <ul>{Object.entries(snapshot.excluded).map(([reason, count]) =>
        <li key={reason}>{count} · {reason}</li>)}</ul>
    </details>}
    <details>
      <summary><GitFork />Static connections<ChevronDown /></summary>
      {snapshot.edge_count !== undefined && snapshot.edges.length < snapshot.edge_count &&
        <p>Showing {snapshot.edges.length} of {snapshot.edge_count} connections.</p>}
      {!snapshot.edges.length && <p>No resolved connections in this snapshot.</p>}
      {snapshot.edges.map((edge, i) => <div className="edge" key={i}>
        <bdi>{edge.source}</bdi><ArrowRight aria-label="to" /><bdi>{edge.target}</bdi>
      </div>)}
    </details>
  </div>;
}

export function Review({ snapshot, route, live }: Props) {
  const { issue, files, warnings, analysis_id: id } = snapshot;
  const manual = id === "example";
  const replay = id === "recording";
  const verified = id === "xarray";
  const generated = useTask<Draft>(live?.describe);
  const draft = verified ? xarray.draft : manual ? example.draft : replay ? recording.draft : generated.result;
  const selected = files[route.index] ? route.index : 0;
  const file = files[selected];
  const repoName = snapshot.repo_url.replace("https://github.com/", "");
  const destination = !live && !draft ? route.id : id;
  const jump = (index: number) => navigate(destination, { index });
  return <section className={"review" + (route.id ? " expanded" : "")} aria-label="Issue review">
    <div className="toolbar">
      <div className="crumbs">
        {(manual || replay || verified) && <span className="example"><Tag />{manual ? "Example" : verified ? "Verified" : "Replay"}</span>}
        <a href={snapshot.repo_url + (issue ? "/issues/" + issue.number : "")} target="_blank" rel="noreferrer">
          <bdi>{repoName}</bdi>{issue && <span>#{issue.number}</span>}<ArrowUpRight />
        </a>
      </div>
      <a className="sha" href={snapshot.repo_url + "/tree/" + snapshot.sha} title={snapshot.sha} target="_blank" rel="noreferrer">
        <GitCommitHorizontal />{snapshot.sha.slice(0, 8)}
      </a>
      {manual ? <span className="origin">Recorded source · Hand-authored draft</span>
        : verified ? <span className="origin">Recorded · Qwen2.5-Coder 7B · {xarray.draft.tokens} tokens</span>
        : replay ? <span className="origin">Recorded · Qwen2.5-Coder 1.5B · {recording.tokens} tokens</span> : live && <>
        <span className="origin">{snapshot.from_cache ? "Cache hit" : "Cache miss"} · {snapshot.arm}</span>
        <a href={live.downloadUrl(id)} download className="plain"><FileText />Report</a>
        <button className="plain" onClick={() => live.refresh({ analysis_id: id })}><RefreshCw />Refresh</button>
      </>}
    </div>
    {issue && <p className="mobile-title"><bdi>{issue.title}</bdi></p>}
    {!!warnings.length && <details className="warnings">
      <summary><CircleAlert />Partial analysis · {warnings.length} scope {warnings.length === 1 ? "note" : "notes"}<ChevronDown /></summary>
      <ul>{warnings.map((warning, i) => <li key={i}>{warning}</li>)}</ul>
    </details>}
    <div className="mobile-switch" role="group" aria-label="Review panels">
      {(["issue", "code", "checks"] as const).map(pane =>
        <button key={pane} aria-pressed={route.pane === pane} onClick={() => navigate(destination, { ...route, pane })}>{pane}</button>)}
    </div>
    <div className="panels" data-pane={route.pane}>
      <section className="issue">
        <h2>{issue ? "Issue" : "Repository"}</h2>
        <h3><bdi>{issue?.title || repoName}</bdi></h3>
        {issue && <div className="description" tabIndex={0} dir="auto">{issue.body || "No description provided."}</div>}
        <h2>Relevant files</h2>
        <div className="files">
          {files.map((item, index) => <button key={index}
            aria-pressed={selected === index && route.view === "source"} onClick={() => jump(index)} title={item.path}>
            <FileCode2 />{route.id.startsWith("review-") ? <bdi className="full-path">{item.path}</bdi> :
              <bdi>{item.path.split("/").pop()}</bdi>}<span>L{item.start}–{item.end}</span>
          </button>)}
          {!files.length && <p>No matches.</p>}
        </div>
      </section>
      <section className="editor" aria-label="Source and draft">
        <Editor downloadUrl={live?.downloadUrl} snapshot={snapshot} file={file} draft={draft} diff={route.view === "diff"}
          switchView={diff => navigate(destination, { index: selected, view: diff ? "diff" : "source" })}
          generate={() => live && generated.start(signal => live.generate(snapshot, signal))} busy={generated.busy} />
        {generated.busy && <button onClick={generated.cancel}>Cancel</button>}
        {generated.error && <p className="error detail" role="alert">{generated.error}</p>}
        {snapshot.summary && <div className="detail summary">
          <h3>{manual || replay || verified ? "Why it matters" : "Analysis summary"}</h3>
          <p>{snapshot.summary}</p>
        </div>}
      </section>
      <section className="checks">
        <Checks manual={manual} checks={draft ? [
          ...snapshot.checks.filter(check => !draft.checks.some(updated => updated.name === check.name)),
          ...draft.checks,
        ] : snapshot.checks} />
      </section>
    </div>
    {manual ? <div className="provenance">
      <span>Paraphrased Click issue • Synthetic draft • No model or repository tests run</span>
      <a href="/click-license.txt" target="_blank" rel="noreferrer">Source license<ArrowUpRight /></a>
    </div> : verified ? <div className="provenance">
      <span>Paraphrased xarray issue · Top 3 of 8 results · Hybrid ranking · Selected tests only</span>
      <a href="/xarray-license.txt" target="_blank" rel="noreferrer">Source license<ArrowUpRight /></a>
    </div> : replay ? <div className="provenance">
      <span>Paraphrased pytest issue · Top 3 of 8 results · Graph ranking · No tests in original run</span>
      <a href="/pytest-license.txt" target="_blank" rel="noreferrer">Source license<ArrowUpRight /></a>
    </div> : live && <SourceTools snapshot={snapshot} live={live} />}
  </section>;
}
