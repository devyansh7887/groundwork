import { ArrowRight, GitPullRequest, LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Library, restore } from "./Workspace";
import { Contribution } from "./Contribution";
import { ProjectIntro, RepositoryView } from "./RepositoryView";
import { analyzePublic, explore, openIssues, target, type Repository } from "@/publicAnalysis";
import { navigate, type Route } from "@/navigation";
import type { Analysis } from "@/snapshots";
import { Review } from "@/components/Review";

const subscribeReady = () => () => {};

type Props = { repository?: Repository; setRepository: (data: Repository) => void; route: Route; active?: Analysis; onResult: (data: Analysis) => void };

export function Workbench({ repository, setRepository, route, active, onResult }: Props) {
  // Ignore input until React can receive the first paste and update the submit action.
  const ready = useSyncExternalStore(subscribeReady, () => true, () => false);
  useEffect(() => {
    if (route.id.startsWith("review-") && "review-" + active?.analysis_id !== route.id) {
      const work = restore(route.id.slice(7));
      if (work) onResult(work.data);
    }
  },[active,route.id,onResult]);
  const current = active && "review-" + active.analysis_id === route.id ? active : undefined;
  const browsing = route.id === "repository" ? repository : undefined;
  const [edited, setEdited] = useState<string>();
  const url = edited ?? (current ? current.repo_url + "/issues/" + current.issue?.number
    : browsing ? "https://github.com/" + browsing.repo : "");
  const input = target(url);
  const isRepo = input && !input.number;
  const [error, setError] = useState("");
  const [progress, setProgress] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => {
    function cancel() {
      request.current?.abort();
      request.current = null;
      setProgress("");
      setEdited(undefined);
      setError("");
    }
    window.addEventListener("hashchange", cancel);
    return () => {
      window.removeEventListener("hashchange", cancel);
      request.current?.abort();
    };
  }, []);

  async function submit(action: "submit" | "more" | number = "submit") {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setError("");
    try {
      if (action === "more" && browsing) {
        setProgress("Loading more issues");
        const next = await openIssues(browsing.repo, browsing.page + 1,
          AbortSignal.any([controller.signal, AbortSignal.timeout(30000)]));
        if (controller.signal.aborted) return;
        const seen = new Set(browsing.issues.map(item => item.number));
        setRepository({ ...browsing, ...next, issues: [...browsing.issues, ...next.issues.filter(item => !seen.has(item.number))] });
        return;
      }
      if (action === "submit" && input && !input.number) {
        const data = await explore(input.repo, controller.signal, setProgress);
        if (controller.signal.aborted) return;
        setRepository(data);
        setEdited(undefined);
        navigate("repository");
        return;
      }
      const choice = typeof action === "number" ? browsing : undefined;
      const issueUrl = choice ? "https://github.com/" + choice.repo + "/issues/" + action : url;
      const data = await analyzePublic(issueUrl, controller.signal, setProgress, choice);
      if (controller.signal.aborted) return;
      setEdited(undefined);
      onResult(data);
      window.scrollTo(0, 0);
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
    <section className={"intro finder" + (current || browsing ? "" : " landing")}>
      <div className="entry">
        <p className="eyebrow">Public GitHub repositories</p>
        <h1>Go from issue to pull request.</h1>
        <p id="url-help">Paste a public GitHub link. Learn what the project does, choose a bug and prepare a tested fix.</p>
        <form noValidate onSubmit={event => { event.preventDefault(); void submit(); }}>
          <div className="query">
            <label><GitPullRequest aria-hidden="true" />
              <input aria-label="GitHub repository or issue URL" type="url" disabled={!ready} autoComplete="off" readOnly={!!progress}
                aria-describedby="url-help" placeholder="https://github.com/owner/repo" value={url}
                onChange={e => { setEdited(e.target.value); setError(""); }} />
            </label>
            <button type="submit" className="primary" disabled={!ready || !!progress}>
              {isRepo ? "Explore repository" : url.trim() ? "Analyze issue" : "Explore"}{progress ? <LoaderCircle className="spin" /> : <ArrowRight />}
            </button>
          </div>
          {progress ? <div className="aux"><p role="status">{progress}</p>
            <button type="button" onClick={() => request.current?.abort()}>Cancel</button></div>
            : <div className="aux">
              <button className="plain accent" type="button" onClick={() => {
                setEdited("https://github.com/anomalyco/blood"); setError("");
              }}>Try anomalyco/blood</button>
              <button className="plain accent" type="button" onClick={() => {
                setEdited("https://github.com/psf/requests/issues/2316"); setError("");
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
    {!current && !browsing && !progress && <Library resume={data=>{
      setEdited(undefined); setError(""); onResult(data);
      navigate("review-"+data.analysis_id,{view:"source"}); window.scrollTo(0,0);
    }} />}
    {current && repository && current.repo_url === "https://github.com/" + repository.repo &&
      <button className="plain" onClick={() => navigate("repository")}>← Back to open issues</button>}
    {browsing ? <RepositoryView key={browsing.repo} data={browsing} busy={!!progress}
      select={number => { window.scrollTo(0, 0); void submit(number); }} more={() => void submit("more")} /> :
    current && !progress && !error ? <>
      {current.overview && current.guide && <ProjectIntro info={current.overview} base={current.repo_url}
        branch={current.guide.branch} sha={current.sha} />}
      <Contribution key={current.analysis_id} data={current} />
      <Review key={"source-" + current.analysis_id} snapshot={current} route={{ ...route, view: "source" }} /></> :
      <section className="scope" aria-label="How analysis works">
        <div><h2>Direct from GitHub</h2><p>Your browser reads public files and issues directly from GitHub. No account or API key needed.</p></div>
        <div><h2>Ranked source</h2><p>Issue terms and line references guide a sample of up to 24 source files, including Blood, C, Python and TypeScript.</p></div>
        <div><h2>Review the evidence</h2><p>Save your workspace and test locally. Browser ranking uses search rules. Benchmark scores measure a separate Python pipeline. The <a href="https://github.com/devyansh7887/groundwork#run-locally">local workbench</a> adds hybrid retrieval and optional AI drafts.</p></div>
      </section>}
  </>;
}
