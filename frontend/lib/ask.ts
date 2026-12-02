import { SSEParser } from "./sse";
import type { Done, Source, TraceStep } from "./types";

// Empty in dev: the browser calls /api/* on the Next.js server, which forwards it (next.config.ts).
// Day 7 (Vercel): the public HTTPS API.
// trim(): a space pasted into the Vercel env var made every call an invalid URL (Day 7).
export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "").trim().replace(/\/$/, "");

export interface AskHandlers {
  onSources: (documents: Source[], retrieveMs: number) => void;
  onToken: (text: string) => void;
  onDone: (done: Done) => void;
  // R6 guarded pipeline only: the evidence check started; the streamed answer failed it and is withdrawn.
  onChecking?: () => void;
  onRetract?: () => void;
  onError: (message: string, traceUrl: string | null, steps?: TraceStep[]) => void;
}

/** A failure before or outside the stream (network, HTTP status, stream cut). The message is shown to the user. */
export class AskError extends Error {}

/** POST the question and call the handlers as each SSE event arrives. Resolves when the stream ends.
 * history = earlier turns of the same thread (followUpHistory); the server's pipeline decides whether to use them. */
export async function ask(
  question: string,
  handlers: AskHandlers,
  signal: AbortSignal,
  history: { question: string; answer: string }[] = [],
): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ question, history }),
      signal,
    });
  } catch (e) {
    if (signal.aborted) throw e;
    throw new AskError("Can't reach the API. Is the backend (or the SSH tunnel to it) running?");
  }
  if (res.status === 422) throw new AskError("A question must be 1 to 2,000 characters.");
  if (res.status === 429) {
    // Rate limit (backend/groundwork/api/ratelimit.py): the server's message says which limit and how long to wait.
    const body = await res.json().catch(() => null);
    throw new AskError(typeof body?.detail === "string" ? body.detail : "Too many questions. Please try again later.");
  }
  if (!res.ok || !res.body) throw new AskError(`The API answered HTTP ${res.status}.`);

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  const parser = new SSEParser();
  let finished = false;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    for (const ev of parser.feed(value)) {
      const data = JSON.parse(ev.data);
      if (ev.event === "sources") handlers.onSources(data.documents, data.retrieve_ms);
      else if (ev.event === "token") handlers.onToken(data.text);
      else if (ev.event === "checking") handlers.onChecking?.();
      else if (ev.event === "retract") handlers.onRetract?.();
      else if (ev.event === "done") {
        finished = true;
        handlers.onDone(data as Done);
      } else if (ev.event === "error") {
        finished = true;
        handlers.onError(data.message, data.trace_url ?? null, data.steps);
      }
    }
  }
  if (!finished) throw new AskError("The answer stream ended early.");
}

export async function checkHealth(signal?: AbortSignal): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/api/health`, { signal, cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}
