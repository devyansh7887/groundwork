import { CodeXml, ExternalLink, FileDiff, FileCode2, Download, LoaderCircle } from "lucide-react";
import { permalink, type Analysis, type Draft, type Source } from "@/snapshots";

const words = /(#.*$|\/\/.*$|"[^"\n]*"|'[^'\n]*'|\b(?:def|class|return|if|else|elif|import|as|from|try|except|for|while|in|not|is|await|async|const|let|function|export|type|None|True|False|false|true|self)\b|\b[a-zA-Z_]\w*(?=\())/g;

function Highlight({ text }: { text: string }) {
  if (text.length > 600) return text;
  return text.split(words).map((token, index) => {
    if (index % 2 === 0) return token;
    const kind = /^[#/]/.test(token) ? "comment" : /^['"]/.test(token) ? "string"
      : /^(self|None|True|False|true|false)$/.test(token) ? "value"
      : /^(def|class|return|if|else|elif|import|as|from|try|except|for|while|in|not|is|await|async|const|let|function|export|type)$/.test(token) ? "keyword" : "function";
    return <span key={index} className={kind}>{token}</span>;
  });
}

function Patch({ diff }: { diff: string }) {
  return <pre className="source" tabIndex={0} aria-label="Unified diff"><code>
    {diff.replace(/\n$/, "").split("\n").map((line, index) => {
      const kind = /^(--- |\+\+\+ |@@)/.test(line) ? "meta" : line[0] === "+" ? "added" : line[0] === "-" ? "removed" : "";
      return <span key={index} className={"row " + kind}>{line}</span>;
    })}
  </code></pre>;
}

export function Excerpt({ snapshot, file }: { snapshot: Analysis; file: Source }) {
  return <>
    <div className="filename">
      <FileCode2 /><bdi>{file.path}</bdi>
      <a href={permalink(snapshot, file)} target="_blank" rel="noreferrer" aria-label={"L" + file.start + "–" + file.end + " on GitHub"}>
        L{file.start}–{file.end}<ExternalLink />
      </a>
    </div>
    <pre className="source" tabIndex={0} aria-label="Pinned source"><code>
      {file.quote.split("\n").map((text, offset) => {
        const line = offset + file.start;
        const focus = file.focus === line || (snapshot.analysis_id === "xarray" && file.path === "xarray/core/merge.py" && line === 504) ||
          (snapshot.analysis_id === "example" && line === 470) ||
          (snapshot.analysis_id === "recording" && file.path === "src/_pytest/python.py" && line === 289);
        return <span className={"row" + (focus ? " focus" : "")} key={line}>
          <a href={permalink(snapshot, file, line)} target="_blank" rel="noreferrer" aria-label={"Open line " + line + " on GitHub"}>{line}</a>
          <Highlight text={text} />
        </span>;
      })}
    </code></pre>
  </>;
}

type EditorProps = {
  downloadUrl?: typeof import("@/api").downloadUrl; snapshot: Analysis; file?: Source; draft?: Draft; diff: boolean;
  switchView: (diff: boolean) => void; generate: () => void; busy: boolean;
};

export function Editor({ downloadUrl, snapshot, file, draft, diff, switchView, generate, busy }: EditorProps) {
  const manual = snapshot.analysis_id === "example";
  const verified = snapshot.analysis_id === "xarray" && !downloadUrl;
  const last = draft?.attempts.at(-1);
  const ready = snapshot.issue && snapshot.provider && !!snapshot.files.length;
  const blocked = !snapshot.issue ? "Choose a Python issue to draft a patch."
    : snapshot.files.length && !snapshot.files.some(item => item.path.endsWith(".py"))
    ? "Drafting needs a Python implementation. JavaScript and TypeScript support source review only."
    : snapshot.checks.find(check => check.name === "Generated")?.reason
      ?? (!snapshot.provider ? "No model provider is configured." : "Drafting needs at least one source excerpt.");
  const url = draft && (manual || verified || snapshot.analysis_id === "recording" ? "data:text/x-diff;charset=utf-8," + encodeURIComponent(draft.diff)
    : downloadUrl?.(snapshot.analysis_id, draft.draft_id));
  return <>
    <div className="views">
      <button aria-pressed={!diff} onClick={() => switchView(false)}><CodeXml />Source</button>
      {(draft || downloadUrl) && <button aria-pressed={diff} onClick={() => switchView(true)}><FileDiff />Draft diff</button>}
    </div>
    {!diff && (file ? <>
      <Excerpt key={file.path + file.start} snapshot={snapshot} file={file} />
      <div className="detail">
        <h3><span className={"label " + file.status}>{file.status}</span><bdi>{file.symbol || "File excerpt"}</bdi></h3>
        {file.claim && <p>{file.claim}</p>}
        <p>{file.detail || file.reason}</p>
        {!manual && file.detail && file.reason !== file.detail && <p>{file.reason}</p>}
      </div>
    </> : <p className="detail">No matching source windows. Review the scope and try another issue.</p>)}
    {diff && (draft ? <>
      {draft.diff && <Patch diff={draft.diff} />}
      <div className="detail">
        {draft.attempts.length > 1 && <details><summary>First attempt</summary>
          <p>{draft.attempts[0].error || (draft.attempts[0].reason === "expanded" ? "Requested more source context." : "See the original draft below.")}</p>
          {draft.attempts[0].diff && <Patch diff={draft.attempts[0].diff} />}
        </details>}
        {last?.edit?.summary && draft.diff && <>
          <h3>Model suggestion · Unverified</h3>
          <p dir="auto">{last.edit.summary}</p>
        </>}
        {draft.diff && last?.citations?.map((anchor, i) => <details key={i} className="anchor">
          <summary>Original lines · {anchor.path} · L{anchor.start}–{anchor.end}</summary>
          <pre tabIndex={0} aria-label="Original lines">{anchor.quote}</pre>
          <a href={permalink(snapshot, anchor)} target="_blank" rel="noreferrer">View on GitHub<ExternalLink /></a>
        </details>)}
        {last?.model_s !== undefined && <p>Last model call {last.model_s.toFixed(2)} s
          {draft.tokens != null && <> · {draft.tokens} tokens across {draft.attempts.length} {draft.attempts.length === 1 ? "attempt" : "attempts"}</>}</p>}
        {draft.diff ? <a className="button" href={url} download={verified ? "groundwork-xarray.patch" : "groundwork-untested.patch"}><Download />{verified ? "Download tested patch" : "Download untested draft"}</a>
          : <p role="status">No patch available. {draft.attempts.at(-1)?.error || "Review the checks."}</p>}
        <p>{manual ? "Hand-authored example. " : ""}Inspect every change and run tests in isolation before use.</p>
      </div>
    </> : <div className="detail">
      {!ready ? <p>Drafting unavailable. {blocked}</p>
        : <>
          <p>Send this issue and its source windows to the configured model. Repository tests will remain unavailable without a sandbox.</p>
          <button className="primary" onClick={generate} disabled={busy}>{busy && <LoaderCircle className="spin" />}Generate draft</button>
        </>}
    </div>)}
  </>;
}
