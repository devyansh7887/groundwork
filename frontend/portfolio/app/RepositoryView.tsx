import { useMemo, useState } from "react";
import { ArrowRight, ArrowUpRight, FileCode2, Folder, GitBranch } from "lucide-react";
import type { Overview } from "@/snapshots";
import { defaults, fit, IssueFit, order, starter } from "./IssueFit";
import { ProjectMap } from "./ProjectMap";
import "./overview.css";
import type { Repository } from "@/publicAnalysis";

type Props = { data: Repository; select: (number: number) => void; more: () => void; busy: boolean };

function Files({ data }: Pick<Props, "data">) {
  const [dir, setDir] = useState("");
  const [filter, setFilter] = useState("");
  const [limit, setLimit] = useState(40);
  const files = useMemo(() => data.tree.tree.filter(item => item.type === "blob" &&
    item.path.split("/").every(part => part && part !== "." && part !== "..")), [data.tree]);
  const entries = useMemo(() => {
    const names = new Map<string, boolean>();
    for (const { path } of files) {
      if (filter) {
        if (path.toLowerCase().includes(filter.toLowerCase())) names.set(path, false);
      } else if (path.startsWith(dir)) {
        const rest = path.slice(dir.length);
        names.set(rest.split("/")[0], rest.includes("/"));
      }
    }
    return [...names].sort((a, b) => Number(b[1]) - Number(a[1]) || a[0].localeCompare(b[0]));
  }, [dir, filter, files]);
  function move(next: string) {
    setDir(next);
    setLimit(40);
  }
  return <section aria-label="Repository files">
    <h3>Files <small>{files.length.toLocaleString("en-US")}{data.tree.truncated && "+"}</small></h3>
    {data.tree.truncated && <p>GitHub returned a partial tree.</p>}
    <input type="search" value={filter} aria-label="Find a file" placeholder="Find a file by path"
      onChange={event => { setFilter(event.target.value); move(""); }} />
    {dir && <button className="plain" onClick={() => move(dir.slice(0, dir.lastIndexOf("/", dir.length - 2) + 1))}>
      ↑ {dir}</button>}
    <div className="paths">
      {entries.slice(0, limit).map(([name, folder]) => folder ?
        <button key={name} onClick={() => move(dir + name + "/")}><Folder />{name}</button> :
        <a key={name} target="_blank" rel="noreferrer" href={"https://github.com/" + data.repo + "/blob/" + data.sha +
          "/" + (dir + name).split("/").map(encodeURIComponent).join("/")}><FileCode2 />{name}<ArrowUpRight /></a>)}
      {!entries.length && <p>No matching files.</p>}
      {entries.length > limit && <button onClick={() => setLimit(limit + 40)}>More files</button>}
    </div>
  </section>;
}

export function ProjectIntro({ info, base, sha, branch }: {
  info: Overview; base: string; sha: string; branch: string;
}) {
  const link = (path: string) => base + (path.endsWith("/") ? "/tree/" : "/blob/") + sha + "/" + path;
  return <section className="project-intro" aria-label="Repository overview">
    <p className="eyebrow">Meet the project{info.language && " · " + info.language}</p>
    <div className="project-name">
      <h2><a href={base} target="_blank" rel="noreferrer">{base.slice("https://github.com/".length)}<ArrowUpRight /></a></h2>
      <a href={base + "/tree/" + sha} target="_blank" rel="noreferrer"><GitBranch />{branch} · {sha.slice(0, 8)}</a>
    </div>
    <p>{info.summary || "No project description was available. Check the project documentation before choosing an issue."}</p>
    {info.orientation && <p className="project-orientation">{info.orientation}</p>}
    <div className="landmarks">
      {info.readme && <a href={link(info.readme)} target="_blank" rel="noreferrer">
        <strong>README</strong>{info.excerpt ? "Read the full introduction" : "Start with the documentation"}</a>}
      {info.landmarks.map(item => <a href={link(item.path)} key={item.path} target="_blank" rel="noreferrer">
        <strong>{item.path}</strong>{item.purpose}</a>)}
    </div>
  </section>;
}

export function RepositoryView({ data, select, more, busy }: Props) {
  const [query, setQuery] = useState("");
  const [first, setFirst] = useState(false);
  const [available, setAvailable] = useState(false);
  const [preferences, setPreferences] = useState(defaults);
  const personalize = Object.values(preferences).some(Boolean);
  const results = data.issues.filter(issue => (!first || starter(issue)) && (!available || !issue.assignees?.length) &&
    ["#" + issue.number, issue.title, ...(issue.labels ?? []).map(label => typeof label === "string" ? label : label.name)]
      .some(value => value.toLowerCase().includes(query.trim().toLowerCase())))
    .map(issue => fit(issue, preferences));
  if (personalize) results.sort(order);
  return <article className="explorer">
    <ProjectIntro info={data.overview} base={"https://github.com/" + data.repo} branch={data.info.default_branch} sha={data.sha} />
    <ProjectMap data={data} />
    <div className="repo-grid">
      <section aria-label="Open issues">
        <h3>Open issues <small>{data.issues.length} loaded</small></h3>
        {!!data.issues.length && <>
          <p>Choose a bug you can reproduce. Check the discussion before starting. The test workflow is for bug fixes. For documentation, follow the contributor guide and <a style={{textDecoration:"underline"}} href={"https://github.com/"+data.repo+"/issues"} target="_blank" rel="noreferrer">open the issue on GitHub</a>.</p>
          <IssueFit value={preferences} update={setPreferences} />
          <input type="search" aria-label="Search loaded issues" placeholder="Search by title, number or label"
            value={query} onChange={event => setQuery(event.target.value)} />
          <div className="issue-filters">
            <button aria-pressed={first} onClick={() => setFirst(!first)}>Good first issue</button>
            <button aria-pressed={available} onClick={() => setAvailable(!available)}>Unassigned</button>
            <span role="status">{results.length ? results.length + (personalize ? " shown · Sorted by fit" : " shown") : "No matches. Clear a filter or try another search."}</span>
          </div>
        </>}
        {results.map(({issue, reasons, warnings}) => <button className="issue-choice" key={issue.number} disabled={busy} onClick={() => select(issue.number)}>
          <small>#{issue.number}</small><bdi>{issue.title}
            {!!reasons.length && <span>{reasons.join(" · ")}</span>}
            {!!warnings.length && <span className="fit-caution">{warnings.join(" · ")}</span>}
          </bdi><ArrowRight />
        </button>)}
        {!data.issues.length && <p>{data.info.has_issues === false ? "Issues are disabled for this repository."
          : data.more ? "No open issues in these results. Load more to continue." : "No open issues."}</p>}
        {data.more && <button className="plain" disabled={busy} onClick={more}>Load more issues</button>}
      </section>
      <Files data={data} />
    </div>
  </article>;
}
