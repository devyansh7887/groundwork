import { useMemo, useState } from "react";
import { ArrowUpRight, ChevronRight } from "lucide-react";
import type { Repository } from "@/publicAnalysis";

const stops = [
  ["Start here", /^(?:(?:docs|\.github)\/)?(?:readme|contributing|developing|getting.started)(?:\.\w+)?$/i,
    "Check the supported versions and contribution rules. Note how to build and run tests before choosing an issue."],
  ["Examples", /^(?:examples?|samples?|demos?)\//i,
    "Find a small example. Compare its input and expected output with the report."],
  ["Code", /\.(?:[cm]?[jt]sx?|py|java|go|c|cc|cpp|rs|blood|rb|swift|kt|php)$/i,
    "Follow a function from the example or issue into an implementation file. Search Files below for its name or module."],
  ["Tests", /(?:^|\/)(?:tests?|specs?|__tests__)\/|(?:^|\/)test_|[._](?:spec|tests?)\./i,
    "Look for a nearby case and follow its setup. Add one assertion for the behavior you expected."],
  ["Checks", /^(?:\.github\/workflows\/[^/]+\.ya?ml|Makefile|tox\.ini|package\.json|pyproject\.toml|Cargo\.toml|go\.mod)$/i,
    "Read how the project builds and tests changes. Review commands before running them in an isolated checkout."],
] as const;

export function ProjectMap({ data }: { data: Repository }) {
  const [selected, setSelected] = useState(0);
  const routes = useMemo(() => {
    const paths = data.tree.tree.filter(row => row.type === "blob" && /^100(?:644|755)$/.test(row.mode)
      && row.path.split("/").every(part => part && part !== "." && part !== "..")
      && !/(?:^|\/)(?:vendor|node_modules|dist|generated)\//.test(row.path)).map(row => row.path);
    return stops.map(([name, pattern, hint]) => {
      const matches = paths.filter(path => pattern.test(path) && (name !== "Code" ||
        (!stops[1][1].test(path) && !stops[3][1].test(path))));
      return { name, hint, count: matches.length, examples: matches.sort((a,b) => a.length - b.length).slice(0,4) };
    }).filter(route => route.count);
  }, [data.tree]);
  const route = routes[selected] ?? routes[0];
  if (!route) return null;
  return <details className="project-map">
    <summary><ChevronRight />Explore the project map</summary>
    <p>Follow the numbered steps or choose a topic. File suggestions come from paths in the {data.tree.truncated ? "partial " : ""}Git tree.</p>
    <div role="group" aria-label="Reading path">
      {routes.map((item,index) => <button key={item.name} aria-pressed={item === route}
        onClick={() => setSelected(index)}>{index + 1}. {item.name}</button>)}
    </div>
    <div aria-live="polite">
      <p>{route.hint}</p>
      {route.examples.map(path => <a key={path} href={"https://github.com/" + data.repo + "/blob/" +
        data.sha + "/" + path.split("/").map(encodeURIComponent).join("/")} target="_blank" rel="noreferrer">
        <bdi>{path}</bdi><ArrowUpRight />
      </a>)}
    </div>
  </details>;
}
