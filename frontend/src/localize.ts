// Separate exact identifier matches from overlap with natural-language words.
// These heuristics select reading locations, never a verdict about the bug.
const stop = new Set("the and this that for with from are was not can should when have but will you use using error issue bug def const function return import class self expected actual result".split(" "));
const words = (text: string) => new Set((text.toLowerCase().match(/[a-z][a-z0-9_]{2,}/g) ?? []).filter(t => !stop.has(t)));
const pieces = (text: string) => words(text.replace(/([a-z])([A-Z])/g, "$1 $2").replaceAll("_", " "));

export function declaration(line: string) {
  const direct = /^\s*(?:(?:export|pub|public|private|static|default|async|unsafe|protected|final|override)\s+)*(?:def|function|class|fn|func|struct|const|var)\s+(?:\([^)]*\)\s*)?(?:\w+\.)*([\w$]+)/.exec(line);
  if (direct) return direct[1];
  const method = /^\s*(?:(?:[\w:<>*]+)\s+){0,6}([\w$]+)\s*\([^;{}]*\)\s*(?:throws\s+\w+\s*)?\{/.exec(line)?.[1];
  return method && !/^(if|while|for|catch|switch|with)$/.test(method) ? method : "";
}

export function ranker(title: string, body: string) {
  const report = (title + "\n" + body).slice(0,16000);
  const query = report.toLowerCase();
  const important = words(title), hints = words(report), tokens = pieces(report);
  const traces = new Map<string, number>();
  for (const m of query.matchAll(/([\w./-]+\.(?:blood|c|h|cpp|hpp|cc|rs|go|java|py|[jt]sx?|[mc]js))["']?(?:,? line |:|#l)(\d{1,7})/g)) {
    traces.set(m[1].replace(/^\.\//, ""), Number(m[2]));
  }
  function reference(path: string) {
    const lower = path.toLowerCase();
    if (traces.has(lower)) return traces.get(lower);
    for (const [key,n] of traces) {
      if (key.endsWith("/" + lower) || (!key.includes("/") && lower.endsWith("/" + key))) return n;
    }
  }
  function match(text: string) {
    let score = 0;
    for (const t of words(text)) {
      if (hints.has(t)) score += (important.has(t) ? 4 : 1) * (t.includes("_") ? 2 : 1);
    }
    return score;
  }
  function pathScore(path: string) {
    const base = path.split("/").pop()!.toLowerCase();
    const auxiliary = /(^|\/)(generated|tests?|fixtures|docs?|examples?|benchmarks?|scripts?)\/|(^|\/)test_|\.(?:test|spec)\.|_tests?\./i.test(path);
    const stem = path.slice(0, path.lastIndexOf("."));
    const overlap = [...pieces(stem)].filter(t => tokens.has(t)).length;
    return (query.includes(path.toLowerCase()) ? 140 : query.includes(base) ? 80 : 0) +
      (reference(path) ? 90 : 0) + match(base) * 2 + match(stem) + overlap * 4 + (auxiliary ? -20 : 0);
  }
  function excerpt(path: string, text: string, sha: string) {
    const lines = text.split("\n"), trace = reference(path);
    let best = -1, index = 0, symbol = "", anchor = -1;
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i].slice(0,1000);
      const name = declaration(line);
      if (name) anchor = i;
      const score = (/^\s*(?:#|\/\/|\*)/.test(line) ? 0.25 : 1) * match(line)
        + (name ? 6 * match(name) : 0) + (trace === i + 1 ? 200 : 0);
      if (score > best) {
        best = score;
        index = i;
        symbol = anchor >= 0 && i - anchor <= 10 ? declaration(lines[anchor].slice(0,1000)) : "";
      }
    }
    const start = Math.max(0, index - 10), end = Math.min(lines.length, index + 18);
    const reason = trace === index + 1 ? "Issue line reference" : best ? "Issue terms in source" : "Path and sample priority";
    const file = {
      path, sha, endsFile: end >= lines.length - 1, following: lines[end], start: start + 1, end, focus: index + 1,
      quote: lines.slice(start, end).join("\n"), symbol, reason, status: "observed" as const,
      detail: "Source matched the Git blob at this commit. " + reason + " at line " + (index + 1) + ". Relevance is estimated.",
    };
    return { score: pathScore(path) + best, file };
  }
  return { pathScore, excerpt };
}
