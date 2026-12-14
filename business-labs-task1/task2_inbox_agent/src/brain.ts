/**
 * Client for the Task 1 Knowledge Brain. Task 2 never copies Task 1 code: it only calls POST /ask.
 * Timeout plus one retry; if the Brain is down the draft still gets written, marked "no facts", and is never auto-sent.
 */
import type { BrainAnswer, BrainSource } from "./types.js";

export const BRAIN_URL = process.env.BRAIN_URL ?? "http://127.0.0.1:8000";

interface AskResponse {
  known: boolean;
  answer: string;
  sources: BrainSource[];
}

function isAskResponse(value: unknown): value is AskResponse {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return typeof v.known === "boolean" && typeof v.answer === "string" && Array.isArray(v.sources);
}

export type Fetcher = (url: string, init: RequestInit) => Promise<Response>;

export async function askBrain(
  question: string,
  opts: { baseUrl?: string; timeoutMs?: number; retries?: number; fetcher?: Fetcher } = {},
): Promise<BrainAnswer> {
  const baseUrl = opts.baseUrl ?? BRAIN_URL;
  const retries = opts.retries ?? 1;
  const doFetch: Fetcher = opts.fetcher ?? ((u, i) => fetch(u, i));
  // The Brain accepts 3 to 1000 characters.
  const q = question.replace(/\s+/g, " ").trim().slice(0, 1000);
  if (q.length < 3) return { known: false, answer: "", sources: [], status: "skipped" };

  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await doFetch(`${baseUrl}/ask`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: q }),
        signal: AbortSignal.timeout(opts.timeoutMs ?? 8000),
      });
      if (!res.ok) throw new Error(`Brain answered HTTP ${res.status}`);
      const data: unknown = await res.json();
      if (!isAskResponse(data)) throw new Error("Brain answer had an unexpected shape");
      return { known: data.known, answer: data.answer, sources: data.sources, status: "ok" };
    } catch {
      if (attempt < retries) await new Promise((r) => setTimeout(r, 300 * (attempt + 1)));
    }
  }
  return { known: false, answer: "", sources: [], status: "unreachable" };
}

/** Turns an email into the question to ask the Brain: the subject plus the sentence that holds the question. */
export function questionFromEmail(subject: string, body: string): string {
  const sentences = body.split(/(?<=[.?!])\s+|\n+/).map((s) => s.trim()).filter(Boolean);
  const asked = sentences.find((s) => s.endsWith("?")) ?? sentences[0] ?? "";
  return `${subject}. ${asked}`;
}
