import { ArrowRight, GitPullRequest, LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { analyzePublic } from "@/publicAnalysis";
import { navigate, type Route } from "@/navigation";
import type { Analysis } from "@/snapshots";
import { Review } from "@/components/Review";

type Props = { route: Route; active?: Analysis; onResult: (data: Analysis) => void };

export function Workbench({ route, active, onResult }: Props) {
  const current = active && "review-" + active.analysis_id === route.id ? active : undefined;
  const [url, setUrl] = useState(current ? current.repo_url + "/issues/" + current.issue?.number : "");
  const [error, setError] = useState("");
  const [progress, setProgress] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => {
    function cancel() {
      request.current?.abort();
      request.current = null;
      setProgress("");
    }
    window.addEventListener("hashchange", cancel);
    return () => {
      window.removeEventListener("hashchange", cancel);
      request.current?.abort();
    };
  }, []);

  async function submit() {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setError("");
    try {
      const data = await analyzePublic(url, controller.signal, setProgress);
      if (controller.signal.aborted) return;
      onResult(data);
      navigate("review-" + data.analysis_id, { view: "source" });
    } catch (e) {
      if (controller.signal.aborted) return;
      setError(e instanceof TypeError ? "Could not reach GitHub. Check your connection and the repository URL."
        : e instanceof DOMException ? "GitHub took too long. Please try again."
        : e instanceof Error ? e.message : "Unable to read this issue. Check the URL and try again.");
    } finally {
      if (request.current === controller) {
        request.current = null;
        setProgress("");
      }
    }
  }

  return <>
    <section className={"intro finder" + (current ? "" : " landing")}>
      <div className="entry">
        <p className="eyebrow">Public GitHub issues</p>
        <h1>Find where an issue needs fixing.</h1>
        <p>Paste an issue to rank relevant files and inspect source lines at the latest commit.</p>
        <form noValidate onSubmit={event => { event.preventDefault(); void submit(); }}>
          <div className="query">
            <label><GitPullRequest aria-hidden="true" />
              <input aria-label="GitHub issue URL" type="url" autoComplete="off" readOnly={!!progress}
                placeholder="https://github.com/owner/repo/issues/42" value={url}
                onChange={e => { setUrl(e.target.value); setError(""); }} />
            </label>
            <button type="submit" className="primary" disabled={!!progress}>
              Analyze issue{progress ? <LoaderCircle className="spin" /> : <ArrowRight />}
            </button>
          </div>
          {progress ? <div className="aux"><p role="status">{progress}</p>
            <button type="button" onClick={() => request.current?.abort()}>Cancel</button></div>
            : <div className="aux">
              <button className="plain accent" type="button" onClick={() => {
                setUrl("https://github.com/psf/requests/issues/2316"); setError("");
              }}>Try requests #2316</button>
              <button className="plain" type="button" onClick={() => navigate("xarray/0/code/diff")}>View verified repair</button>
            </div>}
          {error && <p role="alert" className="error">{error}</p>}
          {!current && route.id.startsWith("review-") && !error && !progress &&
            <p role="status">This result was held in memory. Enter the issue URL to analyze it again.</p>}
        </form>
      </div>
      <div className="drawing" aria-hidden="true" />
    </section>
    {current && !progress && !error ? <Review key={current.analysis_id} snapshot={current} route={{ ...route, view: "source" }} /> :
      <section className="scope" aria-label="How analysis works">
        <div><h2>Direct from GitHub</h2><p>Your browser reads the public issue and default branch. No account or API key needed.</p></div>
        <div><h2>Ranked source</h2><p>Issue terms and line references guide a sample of up to 24 Python, JavaScript or TypeScript files.</p></div>
        <div><h2>Review the evidence</h2><p>Follow each excerpt to its commit. The <a href="https://github.com/devyansh7887/groundwork#run-locally">local workbench</a> adds hybrid retrieval and optional AI drafts.</p></div>
      </section>}
  </>;
}
