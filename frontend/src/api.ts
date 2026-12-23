import { z } from "zod";
import { id, analysis, draft, source, github, type Analysis } from "./snapshots";
export { example, github, recording, revision, type Analysis } from "./snapshots";

export const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
const answer = z.object({ answer: z.string(), files: z.array(source) });
const event = z.discriminatedUnion("type", [
  z.object({ type: z.literal("progress"), message: z.string() }),
  z.object({ type: z.literal("error"), message: z.string(), code: z.number() }),
  z.object({ type: z.literal("result"), data: analysis }),
]);
export type Answer = z.infer<typeof answer>;
export type RequestInput = { analysis_id: string } | {
  repo_url: string; revision?: string; issue_number?: number; arm?: "lexical" | "keyword" | "graph";
};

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
  if (result.sha !== sha || (result.diff && !id.safeParse(result.draft_id).success)
      || result.attempts.some(attempt => attempt.citations?.some(anchor => anchor.sha !== sha))) {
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

export function downloadUrl(analysisId: string, draftId?: string) {
  return API + "/api/analysis/" + analysisId + (draftId ? "/draft/" + draftId : "/report");
}
