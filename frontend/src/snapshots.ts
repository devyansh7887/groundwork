import { z } from "zod";
import sample from "./example.json";
import run from "./recording.json";

export const github = /^https:\/\/github\.com\/(?![^/]*--)[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?\/(?!\.+(?:\/|$)|[\w.-]+\.git(?:\/|$))[\w.-]{1,100}(?:\/issues\/([1-9]\d{0,9}))?\/?$/;
export const revision = /^[a-f0-9]{40}$/;
export const id = z.string().regex(/^[a-f0-9]{48}$/);
export const source = z.object({
  focus: z.number().int().positive().optional(),
  endsFile: z.boolean().optional(), following: z.string().optional(),
  sha: z.string().regex(revision).optional(),
  path: z.string().min(1).refine(path => path.split("/").every(part => part && part !== ".." && part !== ".")),
  claim: z.string().optional(), symbol: z.string(), start: z.number().int().positive(), end: z.number().int().positive(),
  quote: z.string(), reason: z.string(),
  status: z.enum(["observed", "inferred", "contradicted", "insufficient"]), detail: z.string(),
}).refine(file => file.end - file.start + 1 === file.quote.split("\n").length);
const checks = z.array(z.object({
  name: z.string(), reason: z.string(), ms: z.number().nonnegative().nullable(),
  status: z.enum(["pass", "fail", "not_run", "unavailable"]),
}));
export const overview = z.object({
  jsTest: z.boolean().optional(),
  orientation: z.string().optional(),
  summary: z.string(), language: z.string(), readme: z.string(), excerpt: z.boolean(),
  landmarks: z.array(z.object({ path: z.string(), purpose: z.string() })),
});
export type Overview = z.infer<typeof overview>;
export const analysis = z.object({
  analysis_id: id.or(z.literal("example")).or(z.literal("recording")).or(z.literal("xarray")), repo_url: z.string().regex(github).refine(url => !github.exec(url)?.[1]),
  sha: z.string().regex(revision), revision: z.string().regex(revision).nullable().optional(), from_cache: z.boolean(),
  issue: z.object({ title: z.string(), body: z.string(), number: z.number().int().positive() }).nullable(),
  overview: overview.optional(),
  guide: z.object({
    branch: z.string(), state: z.string(), assignees: z.array(z.string()), labels: z.array(z.string()),
    paths: z.array(z.string()), archived: z.boolean(),
    related: z.array(z.object({ mentions: z.array(z.string()), number: z.number(), title: z.string(), merged: z.boolean(), open: z.boolean() })),
    timelineRead: z.boolean(),
  }).optional(),
  files: z.array(source), warnings: z.array(z.string()), summary: z.string(),
  provider: z.boolean(), arm: z.string(), checks,
  excluded: z.record(z.string(), z.number().nonnegative()).optional(), edge_count: z.number().int().optional(),
  edges: z.array(z.object({ source: z.string(), target: z.string() })),
}).refine(snapshot =>
  (snapshot.analysis_id === "example" || snapshot.revision !== undefined) &&
  (!snapshot.revision || snapshot.revision === snapshot.sha) &&
  snapshot.files.every(file => file.sha === snapshot.sha || (snapshot.analysis_id === "example" && !file.sha))
);
const anchor = z.object({
  path: source.shape.path, start: source.shape.start, end: source.shape.end, quote: z.string(),
  sha: z.string().regex(revision), kind: z.literal("excerpt"), status: z.literal("observed"),
}).refine(file => file.end - file.start + 1 === file.quote.split("\n").length);
export const draft = z.object({
  diff: z.string(), checks, draft_id: id.or(z.literal("")).or(z.literal("manual")).or(z.literal("recorded")), sha: z.string().regex(revision).optional(),
  tokens: z.number().int().nonnegative().nullable().optional(),
  attempts: z.array(z.object({
    diff: z.string(), error: z.string().nullable(), applies: z.boolean(),
    edit: z.object({ summary: z.string().max(320).optional() }).nullish(),
    reason: z.string().optional(), model_s: z.number().nonnegative().optional(),
    citations: z.array(anchor).optional(),
  })),
});
export type Analysis = z.infer<typeof analysis>;
export type Source = z.infer<typeof source>;
export type Draft = z.infer<typeof draft>;
export const recording = { analysis: analysis.parse(run.analysis), draft: draft.parse(run.draft), tokens: run.tokens };
export const example = { analysis: analysis.parse(sample.analysis), draft: draft.parse(sample.draft) };

export function permalink(snapshot: Analysis, file: Pick<Source, "path" | "start" | "end">, line?: number) {
  const path = file.path.split("/").map(encodeURIComponent).join("/");
  return snapshot.repo_url + "/blob/" + snapshot.sha + "/" + path + "#L" +
    (line !== undefined ? String(line) : file.start + "-L" + file.end);
}
