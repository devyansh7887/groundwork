import { z } from "zod";
import sample from "./example.json";
import run from "./recording.json";

export const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
export const github = /^https:\/\/github\.com\/(?![^/]*--)[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?\/(?!\.+(?:\/|$)|[\w.-]+\.git(?:\/|$))[\w.-]{1,100}(?:\/issues\/([1-9]\d{0,9}))?\/?$/;
export const revision = /^[a-f0-9]{40}$/;
const id = z.string().regex(/^[a-f0-9]{48}$/);
const source = z.object({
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
const analysis = z.object({
  analysis_id: id.or(z.literal("example")).or(z.literal("recording")), repo_url: z.string().regex(github).refine(url => !github.exec(url)?.[1]),
  sha: z.string().regex(revision), revision: z.string().regex(revision).nullable().optional(), from_cache: z.boolean(),
  issue: z.object({ title: z.string(), body: z.string(), number: z.number().int().positive() }).nullable(),
  files: z.array(source), warnings: z.array(z.string()), summary: z.string(),
  provider: z.boolean(), arm: z.string(), checks,
  excluded: z.record(z.string(), z.number().nonnegative()).optional(), edge_count: z.number().int().optional(),
  edges: z.array(z.object({ source: z.string(), target: z.string() })),
}).refine(snapshot =>
  (snapshot.analysis_id === "example" || snapshot.revision !== undefined) &&
  (!snapshot.revision || snapshot.revision === snapshot.sha) &&
  snapshot.files.every(file => file.sha === snapshot.sha || (snapshot.analysis_id === "example" && !file.sha))
);
const draft = z.object({
  diff: z.string(), checks, draft_id: id.or(z.literal("")).or(z.literal("manual")).or(z.literal("recorded")), sha: z.string().regex(revision).optional(),
  attempts: z.array(z.object({ diff: z.string(), error: z.string().nullable(), applies: z.boolean() })),
});
const answer = z.object({ answer: z.string(), files: z.array(source) });
const event = z.discriminatedUnion("type", [
  z.object({ type: z.literal("progress"), message: z.string() }),
  z.object({ type: z.literal("error"), message: z.string(), code: z.number() }),
  z.object({ type: z.literal("result"), data: analysis }),
]);
export type Analysis = z.infer<typeof analysis>;
export type Source = z.infer<typeof source>;
export type Draft = z.infer<typeof draft>;
export type Answer = z.infer<typeof answer>;
export type RequestInput = { analysis_id: string } | {
  repo_url: string; revision?: string; issue_number?: number; arm?: "lexical" | "keyword" | "graph";
};

export const recording = { analysis: analysis.parse(run.analysis), draft: draft.parse(run.draft), tokens: run.tokens };
export const example = { analysis: analysis.parse(sample.analysis), draft: draft.parse(sample.draft) };

class ServiceError extends Error {
  constructor(status: number, message?: string) {
    const fallback = status === 429 ? "Rate limit reached. Wait before retrying."
      : status === 410 ? "This analysis expired. Run the issue again to get a new snapshot."
      : status === 504 || status === 408 ? "The request timed out. Retry when the service is ready."
      : status === 503 ? "The provider is unavailable. Try again later or open the example."
      : "The request failed. Check the input and try again.";
    super([408, 410, 429, 503, 504].includes(status) || !message ? fallback : message.slice(0, 400));
  }
}

export function describe(error: unknown) {
  if (error instanceof ServiceError) return error.message;
  if (error instanceof SyntaxError || error instanceof z.ZodError) return "The service returned incomplete data. Retry the request.";
  if (error instanceof DOMException && error.name === "TimeoutError") return "The request timed out. Retry when the service is ready.";
  if (error instanceof DOMException && error.name === "AbortError") return "Request cancelled.";
  return "Cannot reach the analysis service. Check the backend or open the example.";
}

async function request(path: string, signal: AbortSignal, body?: object) {
  const response = await fetch(API + "/api/" + path, {
    signal, cache: "no-store", credentials: "omit", redirect: "error",
    ...(body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new ServiceError(response.status, typeof payload?.detail === "string" ? payload.detail : undefined);
  }
  return response;
}

export async function analyze(input: RequestInput, signal: AbortSignal, progress: (message: string) => void, previous?: Analysis) {
  const response = await request("analyze", signal, input);
  if (!response.body) throw new ServiceError(502, "The service returned an empty response.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;
      if (buffer.length > 8_000_000) throw new ServiceError(502, "The response is too large to display.");
      let end;
      while ((end = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, end).trimEnd();
        buffer = buffer.slice(end + 1);
        if (!line.startsWith("data:")) continue;
        const item = event.parse(JSON.parse(line.slice(5)));
        if (item.type === "progress") progress(item.message);
        if (item.type === "error") throw new ServiceError(item.code, item.message);
        if (item.type === "result") {
          id.parse(item.data.analysis_id);
          if ("repo_url" in input) {
            const requested = input.repo_url.replace(/\/$/, "").replace(/\/issues\/\d+$/, "").toLowerCase();
            const number = input.issue_number ?? Number(github.exec(input.repo_url)?.[1] ?? 0);
            if (requested !== item.data.repo_url.toLowerCase() ||
                number !== (item.data.issue?.number ?? 0) ||
                item.data.arm !== (input.arm ?? "lexical") ||
                item.data.revision !== (input.revision ?? null)) {
              throw new ServiceError(502, "The returned snapshot does not match this request.");
            }
          } else if (!previous || previous.analysis_id !== input.analysis_id ||
                     previous.repo_url !== item.data.repo_url || previous.issue?.number !== item.data.issue?.number ||
                     previous.arm !== item.data.arm || previous.revision !== item.data.revision) {
            throw new ServiceError(502, "The refresh does not match this analysis.");
          }
          return item.data;
        }
      }
    }
    throw new ServiceError(502, "The stream ended before analysis completed. Retry the request.");
  } finally {
    await reader.cancel().catch(() => undefined);
  }
}

export async function restore(analysisId: string, signal: AbortSignal) {
  const response = await request("analysis/" + id.parse(analysisId), signal);
  const result = analysis.parse(await response.json());
  if (result.analysis_id !== analysisId) throw new ServiceError(502, "The returned snapshot does not match this link.");
  return result;
}

export async function generate({ analysis_id, sha }: Analysis, signal: AbortSignal) {
  const result = draft.parse(await (await request("draft", signal, { analysis_id })).json());
  if (result.sha !== sha || (result.diff && !id.safeParse(result.draft_id).success)) {
    throw new ServiceError(502, "The draft does not match this snapshot.");
  }
  return result;
}

export async function ask({ analysis_id, sha }: Analysis, question: string, signal: AbortSignal) {
  const result = answer.parse(await (await request("qa", signal, { analysis_id, question })).json());
  if (result.files.some(file => file.sha !== sha)) {
    throw new ServiceError(502, "The returned source does not match this snapshot.");
  }
  return result;
}

export function permalink(snapshot: Analysis, file: Source, line?: number) {
  const path = file.path.split("/").map(encodeURIComponent).join("/");
  return snapshot.repo_url + "/blob/" + snapshot.sha + "/" + path + "#L" +
    (line !== undefined ? String(line) : file.start + "-L" + file.end);
}
