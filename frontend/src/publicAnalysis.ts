import { z } from "zod";
import { analysis, github, revision, type Analysis, type Source } from "./snapshots";

const digest = z.string().regex(revision);
const repoInfo = z.object({ full_name: z.string(), default_branch: z.string().min(1),
  visibility: z.literal("public"), private: z.literal(false) });
const issueInfo = z.object({ number: z.number(), repository_url: z.string(), title: z.string(), body: z.string().nullable() });
const commitInfo = z.object({ sha: digest, commit: z.object({ tree: z.object({ sha: digest }) }) });
const manifest = z.object({ sha: digest, truncated: z.boolean().optional(), tree: z.array(z.object({
  type: z.string(), mode: z.string(), path: z.string(), sha: digest, size: z.number().int().optional(),
})).max(50000) });
const rateMessage = "GitHub rate limit reached. Wait before retrying or open the demo.";

async function read(url: string, limit: number, signal: AbortSignal) {
  const response = await fetch(url, { signal, credentials: "omit", redirect: "error", referrerPolicy: "no-referrer" });
  if (!response.ok || !response.body) {
    await response.body?.cancel();
    if ([403, 429].includes(response.status)) throw new Error(rateMessage);
    if (response.status === 404) throw new Error("Public repository or issue not found. Check the URL.");
    throw new Error("GitHub could not return this resource. Try again later.");
  }
  // Enforce the decoded size even if Content-Length is absent or compressed.
  const reader = response.body.getReader();
  const chunks: Uint8Array<ArrayBuffer>[] = [];
  let size = 0;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > limit) throw new Error("This repository exceeds the browser analysis limit.");
      chunks.push(value);
    }
    return new Blob(chunks);
  } finally {
    await reader.cancel();
  }
}

function hex(bytes: ArrayBuffer) {
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
}

const skip = /^(?:node_modules|build|dist|venv|vendor|out|target|__pycache__|third_party)$/i;
function eligible(path: string) {
  return /^[\w@+./-]{1,240}\.(?:py|[jt]sx?|[mc]js)$/.test(path) &&
    !/\.(?:min\.js|d\.ts)$/.test(path) &&
    path.split("/").every(p => p && !/^[.-]|\.$/.test(p) && !skip.test(p));
}

const stop = new Set("the and this that for with from are was not can should when have but will you use using error issue bug def const function return import class self".split(" "));
function terms(text: string) {
  return new Set((text.toLowerCase().match(/[a-z][a-z0-9_]{2,}/g) ?? []).filter(t => !stop.has(t)));
}

function ranker(title: string, body: string) {
  const query = (title + "\n" + body).slice(0, 16000).toLowerCase();
  const important = terms(title), hints = terms(query), traces = new Map<string, number>();
  for (const m of query.matchAll(/([\w.-]+\.(?:py|[jt]sx?|[mc]js))["']?(?:, line |:|#l)(\d{1,7})/g)) {
    traces.set(m[1], Number(m[2]));
  }
  function match(text: string) {
    let score = 0;
    for (const t of terms(text)) {
      if (hints.has(t)) score += (important.has(t) ? 4 : 1) * (t.includes("_") ? 2 : 1);
    }
    return score;
  }
  function pathScore(path: string) {
    const base = path.split("/").pop()!.toLowerCase();
    const auxiliary = /(^|\/)(tests?|fixtures|docs?|examples?|benchmarks?|scripts?|test_[^/]+)\//.test(path) || /(^|\/)test_|\.(?:test|spec)\./.test(path);
    return (query.includes(base) ? 80 : 0) + match(base.replaceAll("_", " ")) * 3 +
      match(path) + (auxiliary ? -20 : 0);
  }
  function excerpt(path: string, text: string, sha: string) {
    const lines = text.split("\n");
    const trace = traces.get(path.split("/").pop()!.toLowerCase());
    let best = -1, index = 0;
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i].slice(0, 1000);
      const definition = /^\s*(?:export )?(?:async )?(?:def|function|class|const)\s+([\w$]+)/.exec(line);
      const score = match(line) + (definition ? 5 * match(definition[1]) : 0) + (trace === i + 1 ? 100 : 0);
      if (score > best) { best = score; index = i; }
    }
    const start = Math.max(0, index - 7), end = Math.min(lines.length, index + 15);
    const file: Source = {
      path, sha, start: start + 1, end, quote: lines.slice(start, end).join("\n"), symbol: "",
      reason: trace === index + 1 ? "Issue line reference" : best ? "Issue terms in source" : "Path and sample priority",
      status: "observed", detail: "Source matched the Git blob at this commit. Relevance is estimated.",
    };
    return { score: pathScore(path) + best, file };
  }
  return { pathScore, excerpt };
}

export async function analyzePublic(url: string, signal: AbortSignal, progress: (message: string) => void): Promise<Analysis> {
  const input = url.trim().split(/[?#]/, 1)[0];
  const number = Number(github.exec(input)?.[1]);
  if (!number) throw new Error("Enter a public GitHub issue URL such as https://github.com/owner/repo/issues/42.");
  const repo = input.split("/").slice(3, 5).join("/");
  const api = "https://api.github.com/repos/" + repo;
  const timeout = AbortSignal.any([signal, AbortSignal.timeout(45000)]);
  async function metadata<T>(route: string, schema: z.ZodType<T>, limit = 512 * 1024) {
    const data = await (await read(api + route, limit, timeout)).text();
    const parsed: unknown = JSON.parse(data);
    if (parsed && typeof parsed === "object" && "pull_request" in parsed) throw new Error("Use an issue URL instead of a pull request.");
    const result = schema.safeParse(parsed);
    if (!result.success) throw new Error("Cannot read this public GitHub repository within browser limits.");
    return result.data;
  }
  progress("Reading the public issue and resolving the default branch");
  const info = await metadata("", repoInfo);
  if (info.full_name.toLowerCase() !== repo.toLowerCase() || /^\.{1,2}$/.test(info.default_branch)) {
    throw new Error("Use the current public repository URL.");
  }
  const raw = await metadata("/issues/" + number, issueInfo);
  if (raw.number !== number || raw.repository_url.toLowerCase() !== api.toLowerCase()) throw new Error("GitHub returned a different issue.");
  const issue = { title: raw.title, body: raw.body ?? "", number };
  const { sha, commit } = await metadata("/commits/" + encodeURIComponent(info.default_branch), commitInfo, 4 << 20);
  progress("Selecting source files at " + sha.slice(0, 8));
  const tree = await metadata("/git/trees/" + commit.tree.sha + "?recursive=1", manifest, 12 << 20);
  if (tree.sha !== commit.tree.sha) throw new Error("GitHub returned a different source tree.");
  const { pathScore, excerpt } = ranker(issue.title, issue.body);
  const candidates = tree.tree.filter(row => row.type === "blob" && /^100(?:644|755)$/.test(row.mode) && eligible(row.path))
    .map(row => ({ ...row, score: pathScore(row.path) }))
    .sort((a, b) => b.score - a.score || (b.size ?? 0) - (a.size ?? 0));
  const selected = [];
  let budget = 4 << 20;
  for (const row of candidates) {
    if (row.size && row.size > 0 && row.size <= Math.min(budget, 256 << 10)) {
      selected.push({ ...row, size: row.size });
      budget -= row.size;
      if (selected.length === 24) break;
    }
  }
  const ranked: ReturnType<typeof excerpt>[] = [];
  for (let offset = 0; offset < selected.length; offset += 4) {
    progress("Checking source files · " + offset + " of " + selected.length);
    const batch = await Promise.allSettled(selected.slice(offset, offset + 4).map(async row => {
      const path = row.path.split("/").map(encodeURIComponent).join("/");
      const blob = await read("https://raw.githubusercontent.com/" + repo + "/" + sha + "/" + path, row.size, timeout);
      if (blob.size !== row.size) return;
      const framed = new Blob(["blob " + row.size + "\0", blob]);
      if (hex(await crypto.subtle.digest("SHA-1", await framed.arrayBuffer())) !== row.sha) return;
      const text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await blob.arrayBuffer());
      if (text.includes("\0") || text.split("\n").some(line => line.length > 4000)) return;
      return excerpt(row.path, text, sha);
    }));
    timeout.throwIfAborted();
    for (const result of batch) {
      if (result.status === "rejected") {
        if (result.reason?.message === rateMessage) throw result.reason;
      } else if (result.value) ranked.push(result.value);
    }
  }
  if (!selected.length) throw new Error("No eligible Python, JavaScript or TypeScript files under 256 KiB found.");
  if (!ranked.length) throw new Error("No readable source matched the Git blobs. Try another issue or retry later.");
  const warnings = [];
  if (tree.truncated) warnings.push("GitHub truncated the source tree.");
  if (candidates.length > selected.length) warnings.push("Large files and files outside the sample were skipped.");
  if (ranked.length < selected.length) warnings.push("Some files were unavailable, unreadable or failed verification.");
  const files = ranked.sort((a, b) => b.score - a.score).slice(0, 8).map(r => r.file);
  return analysis.parse({
    analysis_id: hex(crypto.getRandomValues(new Uint8Array(24)).buffer),
    repo_url: "https://github.com/" + repo, issue, sha, revision: null, from_cache: false, provider: false,
    arm: "Browser ranking", edges: [], files, warnings,
    summary: "Ranked " + ranked.length + " sampled files by issue terms, paths, definitions and line references. These are leads for review on the current default branch. No code was executed.",
    checks: [
      { name: "Source matched", status: "pass", ms: null, reason: "Every displayed excerpt comes from a file checked against the pinned Git tree." },
      { name: "Generated", status: "unavailable", ms: null, reason: "Patch generation requires the local workbench." },
      { name: "Tests", status: "not_run", ms: null, reason: "Browser analysis never executes repository code." },
    ],
  });
}
