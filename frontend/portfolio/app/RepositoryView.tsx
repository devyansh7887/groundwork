import { useMemo, useState } from "react";
import { ArrowRight, ArrowUpRight, FileCode2, Folder, GitBranch } from "lucide-react";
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

export function RepositoryView({ data, select, more, busy }: Props) {
  const base = "https://github.com/" + data.repo;
  return <article className="explorer">
    <header>
      <h2><a href={base} target="_blank" rel="noreferrer">{data.repo}<ArrowUpRight /></a></h2>
      <a href={base + "/tree/" + data.sha} target="_blank" rel="noreferrer">
        <GitBranch />{data.info.default_branch} · {data.sha.slice(0, 8)}</a>
      {data.info.description && <p>{data.info.description}</p>}
    </header>
    <div className="repo-grid">
      <section aria-label="Open issues">
        <h3>Open issues <small>{data.issues.length} loaded</small></h3>
        {data.issues.map(issue => <button key={issue.number} disabled={busy} onClick={() => select(issue.number)}>
          <small>#{issue.number}</small><bdi>{issue.title}
            {!!issue.assignees?.length && <small> · Assigned</small>}
            {issue.labels?.some(label => /good first issue/i.test(typeof label === "string" ? label : label.name)) && <small> · Good first issue</small>}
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
