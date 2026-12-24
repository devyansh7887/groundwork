"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { ArrowRight, ArrowUpRight, BookOpen, CircleAlert, GitPullRequest, LoaderCircle, Settings2, X } from "lucide-react";
import { xarray } from "@/verified";
import { analyze, downloadUrl, ask, describe, example, generate, github, recording, restore, revision, type Analysis, type RequestInput } from "@/api";
import { Benchmark } from "@/components/Benchmark";
import { Review } from "@/components/Review";
import { hashRoute, subscribe, navigate } from "@/navigation";

function Help() {
  const dialog = useRef<HTMLDialogElement>(null);
  return <>
    <button className="plain" onClick={() => dialog.current?.showModal()}><BookOpen />How it works</button>
    <dialog ref={dialog} aria-labelledby="help-title">
      <button className="icon" aria-label="Close" onClick={() => dialog.current?.close()}><X /></button>
      <h2 id="help-title">Review an issue</h2>
      <h3>1. Choose the revision</h3>
      <p>Use a public GitHub issue or repository. By default Groundwork reads the latest commit on the default branch. Specify a full SHA in Options for a historical snapshot.</p>
      <h3>2. Inspect the evidence</h3>
      <p>Open a ranked source window and compare the excerpt with the linked commit. A matching definition alone cannot prove how code behaves.</p>
      <h3>3. Review a draft</h3>
      <p>Python issues can use a configured model. JS and TS are for exploration. Inspect the diff and every check before applying a patch. Groundwork never submits a pull request.</p>
      <h3>What the example shows</h3>
      <p>The Click example is a paraphrased issue with pinned source and a hand-authored draft. Source digests and patch application were checked. No model or repository tests ran.</p>
      <p>Model replay opens a recorded pytest analysis with a local model draft. The issue is paraphrased. Git applied the change, but repository tests were unavailable.</p>
    </dialog>
  </>;
}

function Search({ run, clear }: { run: (input: RequestInput) => void; clear: () => void }) {
  const [text, setText] = useState("");
  const [advanced, setAdvanced] = useState(false);
  const [error, setError] = useState("");
  const issue = github.exec(text.trim())?.[1];
  const repo = github.test(text.trim()) && !issue;
  return <section className="intro">
    <div className="entry">
      <h1>Find where a GitHub issue needs fixing.</h1>
      <p>Trace a public issue to source lines, inspect a draft patch and see what was tested.</p>
      <form noValidate onInput={() => { clear(); setError(""); }} onSubmit={event => {
        event.preventDefault();
        const repo_url = text.trim();
        const fields = new FormData(event.currentTarget);
        const sha = String(fields.get("sha") || "").trim().toLowerCase();
        const number = String(fields.get("number") || "").trim();
        if (!github.test(repo_url)) return setError("Enter a public GitHub URL such as https://github.com/owner/repo/issues/42.");
        if (sha && !revision.test(sha)) return setError("Use all 40 hexadecimal characters of a commit SHA.");
        if (number && !/^[1-9]\d{0,9}$/.test(number)) return setError("Use a positive issue number of up to ten digits.");
        run({ repo_url, arm: "hybrid", revision: sha || undefined, issue_number: number ? Number(number) : undefined });
      }}>
        <div className="query">
          <label><GitPullRequest aria-hidden="true" />
            <input name="url" aria-label="GitHub issue or repository URL" value={text} type="url" autoComplete="off"
              placeholder="https://github.com/owner/repo/issues/42"
              onChange={e => { setText(e.target.value); setError(""); }} />
          </label>
          <button className="primary" type="submit">{repo ? "Analyze" : "Analyze issue"}<ArrowRight /></button>
        </div>
        {(repo || advanced) && <div className="options">
          {!issue && <label>Issue number<input name="number" placeholder="Optional" inputMode="numeric" /></label>}
          {advanced && <label>Commit SHA<input name="sha" placeholder="Default branch tip" spellCheck={false} /></label>}
        </div>}
        {error && <p className="error" role="alert"><CircleAlert />{error}</p>}
        <div className="aux">
          <button className="plain accent" type="button" onClick={() => { clear(); navigate("example"); }}>
            Open example <ArrowUpRight />
          </button>
          <button className="plain" type="button" onClick={() => { clear(); navigate("recording", { view: "diff" }); }}>
            Model replay <ArrowUpRight />
          </button>
          <button type="button" className="plain" aria-expanded={advanced} onClick={() => setAdvanced(!advanced)}><Settings2 />Options</button>
          <span>Public repositories only</span>
        </div>
      </form>
    </div>
    <div className="drawing" aria-hidden="true" />
  </section>;
}

function subscribeHash() { return window.location.hash; }
const serverHash = () => "";

export default function Home() {
  const hash = useSyncExternalStore(subscribe, subscribeHash, serverHash);
  const route = hashRoute(hash);
  const [active, setActive] = useState<Analysis>();
  const [request, setRequest] = useState<RequestInput>();
  const [failure, setFailure] = useState<{ message: string; id?: string }>();
  const [message, setMessage] = useState("");
  const [retry, setRetry] = useState(0);
  const controller = useRef<AbortController | null>(null);

  const snapshot = !route.id || route.id === "example" ? example.analysis
    : route.id === "xarray" ? xarray.analysis
    : route.id === "recording" ? recording.analysis
    : active?.analysis_id === route.id ? active : undefined;
  const benchmark = route.id === "benchmark";
  const missingId = snapshot || benchmark ? undefined : route.id;
  const running = !!message;

  useEffect(() => {
    if (!missingId || running) return;
    const abort = new AbortController();
    restore(missingId, AbortSignal.any([abort.signal, AbortSignal.timeout(15_000)]))
      .then(data => { if (!abort.signal.aborted) setActive(data); })
      .catch(error => { if (!abort.signal.aborted) setFailure({ id: missingId, message: describe(error) }); });
    return () => abort.abort();
  }, [missingId, retry, running]);

  useEffect(() => {
    const stop = () => controller.current?.abort();
    window.addEventListener("pagehide", stop);
    window.addEventListener("popstate", stop);
    return () => {
      stop();
      window.removeEventListener("pagehide", stop);
      window.removeEventListener("popstate", stop);
    };
  }, []);

  async function run(input: RequestInput) {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setFailure(undefined);
    setRequest(input);
    setMessage("Connecting to the analysis service…");
    const signal = AbortSignal.any([current.signal, AbortSignal.timeout(110_000)]);
    try {
      const data = await analyze(input, signal, next => {
        if (!signal.aborted && next) setMessage(next);
      }, snapshot);
      signal.throwIfAborted();
      setActive(data);
      navigate(data.analysis_id);
    } catch (error) {
      if (current === controller.current) setFailure({ message: describe(error) });
    } finally {
      if (current === controller.current) {
        controller.current = null;
        setMessage("");
      }
    }
  }

  function leave(destination: "" | "benchmark") {
    controller.current?.abort();
    controller.current = null;
    setFailure(undefined);
    setMessage("");
    navigate(destination);
  }

  const reset = () => leave("");

  const error = failure && (!failure.id || failure.id === missingId) ? failure.message : "";
  return <>
    <header className="mast"><div className="bounds">
      <button onClick={reset} className="wordmark">Groundwork</button>
      <nav>
        <Help />
        <button className="plain" onClick={() => leave("benchmark")} aria-current={benchmark ? "page" : undefined}>Benchmark</button>
        <a className="plain github-link" href="https://github.com/devyansh7887/groundwork" target="_blank" rel="noreferrer">GitHub<ArrowUpRight /></a>
      </nav>
    </div></header>
    <main className="bounds">
      <div hidden={!!hash || running}><Search run={run} clear={() => setFailure(undefined)} /></div>
      {!!hash && <button className="plain back" onClick={reset}>← New analysis</button>}
      {benchmark ? <Benchmark original={route.index === 1} /> : <>
      {(running || (!snapshot && !error)) && <section className="notice">
        <p role="status"><LoaderCircle className="spin" />{message || "Loading the saved snapshot…"}</p>
        <button onClick={() => running ? controller.current?.abort() : reset()}>Cancel</button>
      </section>}
      {error && !running && <section className="notice">
        <p role="alert" className="error"><CircleAlert />{error}</p>
        <button onClick={() => {
          setFailure(undefined);
          if (failure?.id) setRetry(retry + 1);
          else if (request) run(request);
        }}>Retry</button>
        {!!hash && <button onClick={() => { setFailure(undefined); navigate("example"); }}>Open example</button>}
      </section>}
      {!running && snapshot && (!error || !!route.id) && <Review key={snapshot.analysis_id} snapshot={snapshot} route={route} live={route.id === "xarray" ? undefined : { downloadUrl, ask, generate, describe, refresh: run }} />}
      </>}
    </main>
  </>;
}
