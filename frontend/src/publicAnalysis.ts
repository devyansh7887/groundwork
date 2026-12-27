import { introduction } from "./introduction";
import { z } from "zod";
import { analysis, github, revision, type Analysis, type Source } from "./snapshots";

const digest = z.string().regex(revision);
const repoInfo = z.object({ full_name: z.string(), default_branch: z.string().min(1),
  archived: z.boolean().optional(), description: z.string().nullish(), language: z.string().nullish(), has_issues: z.boolean().optional(),
  visibility: z.literal("public"), private: z.literal(false) });
const issueInfo = z.object({
  state: z.string().optional(), assignees: z.array(z.object({ login: z.string() })).nullish(),
  labels: z.array(z.union([z.string(), z.object({ name: z.string() })])).optional(),
  number: z.number().int().positive(), repository_url: z.string(), title: z.string(), body: z.string().nullable() });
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
  return /^[\w@+./-]{1,240}\.(?:blood|c|h|cpp|hpp|cc|rs|go|java|py|[jt]sx?|[mc]js)$/.test(path) &&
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
  for (const m of query.matchAll(/([\w.-]+\.(?:blood|c|h|cpp|hpp|cc|rs|go|java|py|[jt]sx?|[mc]js))["']?(?:, line |:|#l)(\d{1,7})/g)) {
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
    const auxiliary = /(^|\/)(generated|tests?|fixtures|docs?|examples?|benchmarks?|scripts?|test_[^/]+)\//.test(path) || /(^|\/)test_|\.(?:test|spec)\.|_tests\.blood$/.test(path);
    return (query.includes(path.toLowerCase()) ? 140 : query.includes(base) ? 80 : 0) + match(base.replaceAll("_", " ")) * 3 +
      match(path) + (auxiliary ? -20 : 0);
  }
  function excerpt(path: string, text: string, sha: string) {
    const lines = text.split("\n");
    const trace = traces.get(path.split("/").pop()!.toLowerCase());
    let best = -1, index = 0;
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i].slice(0, 1000);
      const definition = /^\s*(?:export )?(?:async )?(?:def|function|class|const|fn|func|struct)\s+([\w$]+)/.exec(line);
      const score = match(line) + (definition ? 5 * match(definition[1]) : 0) + (trace === i + 1 ? 100 : 0);
      if (score > best) { best = score; index = i; }
    }
    const start = Math.max(0, index - 7), end = Math.min(lines.length, index + 15);
    const file: Source = {
      path, sha, endsFile: end >= lines.length - 1, following: lines[end], start: start + 1, end, quote: lines.slice(start, end).join("\n"), symbol: "",
      reason: trace === index + 1 ? "Issue line reference" : best ? "Issue terms in source" : "Path and sample priority",
      status: "observed", detail: "Source matched the Git blob at this commit. Relevance is estimated.",
    };
    return { score: pathScore(path) + best, file };
  }
  return { pathScore, excerpt };
}

const listing = z.array(issueInfo.extend({
  state: z.string(), pull_request: z.unknown().optional(),
})).max(30);
type Progress = (message: string) => void;
type Issue = z.infer<typeof issueInfo>;

export function target(url: string) {
  const input = url.trim().split(/[?#]/, 1)[0].replace(/\/issues\/?$/, "");
  const match = github.exec(input);
  if (!match) return;
  const repo = input.split("/").slice(3, 5).join("/");
  return { repo, number: match[1] ? Number(match[1]) : undefined };
}

async function metadata<T>(repo: string, route: string, schema: z.ZodType<T>, signal: AbortSignal, limit = 512 * 1024) {
  const data = await (await read("https://api.github.com/repos/" + repo + route, limit, signal)).text();
  const parsed: unknown = JSON.parse(data);
  if (parsed && typeof parsed === "object" && "pull_request" in parsed) throw new Error("Use an issue URL instead of a pull request.");
  const result = schema.safeParse(parsed);
  if (!result.success) throw new Error("Cannot read this public GitHub repository within browser limits.");
  return result.data;
}

async function repository(repo: string, signal: AbortSignal) {
  const info = await metadata(repo, "", repoInfo, signal);
  if (info.full_name.toLowerCase() !== repo.toLowerCase() || /^\.{1,2}$/.test(info.default_branch)) {
    throw new Error("Use the current public repository URL.");
  }
  return info;
}

async function snapshot(repo: string, info: z.infer<typeof repoInfo>, signal: AbortSignal, progress: Progress) {
  const { sha, commit } = await metadata(repo, "/commits/" + encodeURIComponent(info.default_branch), commitInfo, signal, 4 << 20);
  progress("Reading the file tree at " + sha.slice(0, 8));
  const tree = await metadata(repo, "/git/trees/" + commit.tree.sha + "?recursive=1", manifest, signal, 12 << 20);
  if (tree.sha !== commit.tree.sha) throw new Error("GitHub returned a different source tree.");
  const docs = tree.tree.filter(row => row.type === "blob" && /^100(?:644|755)$/.test(row.mode));
  const readme = docs.filter(row => /^(?:(?:docs|\.github)\/)?readme(?:\.(?:md|rst|txt|markdown))?$/i.test(row.path))
    .sort((a, b) => Number(a.path.includes("/")) - Number(b.path.includes("/")))[0];
  let excerpt = "";
  if (readme?.size && readme.size > 0 && readme.size <= 256 << 10) {
    try {
      const blob = await read("https://raw.githubusercontent.com/" + repo + "/" + sha + "/" + readme.path,
        readme.size, AbortSignal.any([signal, AbortSignal.timeout(4500)]));
      const framed = new Blob(["blob " + readme.size + "\0", blob]);
      if (blob.size === readme.size && hex(await crypto.subtle.digest("SHA-1", await framed.arrayBuffer())) === readme.sha)
        excerpt = introduction(await blob.text());
    } catch { signal.throwIfAborted(); } // An unavailable README must not block issue analysis.
  }
  const routes = [
    [/^(?:docs\/|\.github\/)?contributing(?:\.(?:md|rst|txt))?$/i, "Read the contribution rules"],
    [/^(examples?|samples?)\//i, "See how people use it"],
    [/^(src|lib|pkg|packages|app|core|compiler|backend|frontend)\//i, "Explore the implementation"],
    [/^(tests?|specs?|__tests__)\//i, "Find tests to build on"],
    [/^docs?\//i, "Learn the project conventions"],
  ] as const;
  const landmarks = routes.flatMap(([pattern, purpose], index) => {
    const path = docs.find(row => pattern.test(row.path))?.path;
    return path ? [{ path: index ? path.split("/")[0] + "/" : path, purpose }] : [];
  });
  return { sha, tree, overview: {
    summary: excerpt || info.description || "", language: info.language || "",
    readme: readme?.path || "", excerpt: !!excerpt, landmarks,
  } };
}

function belongs(repo: string, issue: Issue) {
  return issue.repository_url.toLowerCase() === "https://api.github.com/repos/" + repo.toLowerCase();
}

export async function openIssues(repo: string, page: number, signal: AbortSignal) {
  const rows = await metadata(repo, "/issues?state=open&per_page=30&page=" + page, listing, signal, 5 << 20);
  const issues = rows.filter(row => !row.pull_request && row.state === "open" && belongs(repo, row));
  return { issues, more: rows.length === 30, page };
}

export async function explore(repo: string, signal: AbortSignal, progress: Progress) {
  const timeout = AbortSignal.any([signal, AbortSignal.timeout(45000)]);
  progress("Reading the public repository");
  const info = await repository(repo, timeout);
  const source = await snapshot(repo, info, timeout, progress);
  progress("Finding open issues");
  const list = info.has_issues === false ? { issues: [], more: false, page: 1 } : await openIssues(repo, 1, timeout);
  return { repo, info, ...source, ...list };
}

export type Repository = Awaited<ReturnType<typeof explore>>;

const reference = z.object({
  event: z.literal("cross-referenced"), source: z.object({ issue: z.object({
    number: z.number().int().positive(), title: z.string(), body: z.string().nullish(), state: z.string(), repository_url: z.string(),
    pull_request: z.object({ merged_at: z.string().nullish() }),
  }) }),
});

async function relatedPulls(repo: string, number: number, signal: AbortSignal) {
  const events = await metadata(repo, "/issues/" + number + "/timeline?per_page=100", z.array(z.unknown()),
    AbortSignal.any([signal, AbortSignal.timeout(7000)]), 4 << 20);
  const related = events.flatMap(event => {
    const parsed = reference.safeParse(event);
    if (!parsed.success) return [];
    const pr = parsed.data.source.issue;
    if (pr.repository_url.toLowerCase() !== "https://api.github.com/repos/" + repo.toLowerCase()) return [];
    const mentions = [...(pr.body ?? "").matchAll(/`([\w./-]+\.\w+)`/g)].map(m => m[1]);
    return [{ mentions, number: pr.number, title: pr.title, merged: !!pr.pull_request.merged_at, open: pr.state === "open" }];
  });
  return { related, timelineRead: events.length < 100 };
}

export async function checkSubmission(data: Analysis, login: string, head: string, signal: AbortSignal) {
  const repo = data.repo_url.slice("https://github.com/".length);
  const number = data.issue!.number;
  const fork = login + "/" + repo.split("/")[1];
  if (!/^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}$/.test(login) || fork.toLowerCase() === repo.toLowerCase())
    throw new Error("Enter the GitHub username that owns your personal fork.");
  const issue = await metadata(repo, "/issues/" + number, issueInfo, signal);
  if (!belongs(repo, issue) || issue.number !== number || issue.state !== "open")
    throw new Error("The issue is no longer open. Recheck it before contributing.");
  const info = await repository(repo, signal);
  if (info.archived || info.default_branch !== data.guide?.branch) throw new Error("The upstream project changed. Analyze the issue again.");
  const origin = await metadata(fork, "", repoInfo.extend({ parent: z.object({ full_name: z.string() }) }), signal);
  if (origin.parent.full_name.toLowerCase() !== repo.toLowerCase()) throw new Error("Your fork has a different parent repository.");
  const ref = await metadata(fork, "/git/ref/heads/fix-" + number, z.object({ object: z.object({ sha: digest }) }), signal);
  if (ref.object.sha !== head) throw new Error("The pushed branch differs from the tested commit. Retest the new commit or push the tested one.");
}

export async function analyzePublic(url: string, signal: AbortSignal, progress: Progress, context?: Repository): Promise<Analysis> {
  const parsed = target(url);
  if (!parsed?.number) throw new Error("Enter a public GitHub repository or issue URL such as https://github.com/owner/repo/issues/42.");
  const { repo, number } = parsed;
  const timeout = AbortSignal.any([signal, AbortSignal.timeout(45000)]);
  progress("Reading the public issue and resolving the default branch");
  const saved = context?.repo === repo ? context : undefined;
  const info = saved?.info ?? await repository(repo, timeout);
  const raw = saved?.issues.find(item => item.number === number) ?? await metadata(repo, "/issues/" + number, issueInfo, timeout);
  if (raw.number !== number || !belongs(repo, raw)) throw new Error("GitHub returned a different issue.");
  const issue = { title: raw.title, body: raw.body ?? "", number };
  const { sha, tree, overview } = saved ?? await snapshot(repo, info, timeout, progress);
  const links = raw.state ? await relatedPulls(repo, number, timeout).catch(() => ({ related: [], timelineRead: false }))
    : { related: [], timelineRead: false };
  timeout.throwIfAborted();
  const mentions = new Set(links.related.flatMap(pr => pr.mentions));
  const paths = tree.tree.filter(row => row.type === "blob" && /^100(?:644|755)$/.test(row.mode) &&
    !row.path.split("/").some(part => !part || part === "." || part === "..") &&
    (mentions.has(row.path) || /^(?:[^/]+|\.github\/[^/]+|docs\/[^/]+|skills\/blood\/SKILL.md)$/i.test(row.path) ||
      /(?:tests?[/_.]|[_.]tests?\.|package\.blood$|AGENTS\.md$|CONTRIBUTING\.md$)/i.test(row.path))).map(row => row.path);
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
  if (!selected.length) throw new Error("No supported source files within the 256 KiB limit. Explore the repository tree on GitHub.");
  if (!ranked.length) throw new Error("No readable source matched the Git blobs. Try another issue or retry later.");
  const warnings = [];
  if (tree.truncated) warnings.push("GitHub truncated the source tree.");
  if (candidates.length > selected.length) warnings.push("Large files and files outside the sample were skipped.");
  if (ranked.length < selected.length) warnings.push("Some files were unavailable, unreadable or failed verification.");
  const files = ranked.sort((a, b) => b.score - a.score).slice(0, 8).map(r => r.file);
  return analysis.parse({
    analysis_id: hex(crypto.getRandomValues(new Uint8Array(24)).buffer),
    repo_url: "https://github.com/" + repo, issue, sha, revision: null, from_cache: false, provider: false,
    overview,
    guide: { branch: info.default_branch, archived: info.archived ?? false, state: raw.state ?? "unknown", paths,
      labels: (raw.labels ?? []).map(label => typeof label === "string" ? label : label.name),
      assignees: (raw.assignees ?? []).map(a => a.login), timelineRead: links.timelineRead,
      related: links.related.map(pr => ({ ...pr, mentions: [...new Set(pr.mentions.filter(path => paths.includes(path)))].slice(0, 6) })) },
    arm: "Browser ranking", edges: [], files, warnings,
    summary: "Ranked " + ranked.length + " sampled files by issue terms, paths, definitions and line references. These are leads for review on the pinned default branch commit. No code was executed.",
    checks: [
      { name: "Source matched", status: "pass", ms: null, reason: "Every displayed excerpt comes from a file checked against the pinned Git tree." },
      { name: "Generated", status: "unavailable", ms: null, reason: "Patch generation requires the local workbench." },
      { name: "Tests", status: "not_run", ms: null, reason: "Browser analysis never executes repository code." },
    ],
  });
}
