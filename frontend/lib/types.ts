// The /api/ask SSE contract (backend/groundwork/api/main.py). Field names match the JSON the backend sends.

export type SourceType =
  | "slack"
  | "gmail"
  | "linear"
  | "google_drive"
  | "hubspot"
  | "fireflies"
  | "github"
  | "jira"
  | "confluence";

/** One retrieved document, from the `sources` event. */
export interface Source {
  doc_id: string;
  source_type: SourceType | string;
  title: string;
  score: number; // RRF score
  bm25_rank: number | null; // rank in the keyword list (null = not in its top 50)
  vector_rank: number | null; // rank in the vector list
  snippet?: string; // ~300-character quote from the doc's best-matching chunk
}

/** The `done` event. */
export interface Done {
  document_ids: string[]; // cited ids, first-cited order, only ids the model was given
  timings: { retrieve_ms: number; ttft_ms: number | null; total_ms: number };
  provider: string;
  llm: {
    model: string;
    input_tokens: number;
    cached_input_tokens: number;
    output_tokens: number;
    cost_usd: number | null; // list price
    retries: number;
    calls?: number; // model calls behind this answer (agent: rewrite + planning + answer; totals above cover all)
  };
  /** Only from the R5 agent pipeline: what it searched and why it stopped. */
  agent?: {
    standalone_question: string | null;
    searches: { tool: string; arguments: Record<string, unknown>; documents: number; error: string | null }[];
    planning_rounds: number;
    llm_calls: number;
    stop_reason: string | null;
    notes: string[];
  };
  trace_url: string | null;
}

export type TurnStatus = "searching" | "answering" | "done" | "error" | "stopped";

/** One question and everything the stream sent back for it. */
export interface Turn {
  id: string;
  question: string;
  askedAt: number; // epoch ms
  status: TurnStatus;
  sources: Source[];
  retrieveMs: number | null;
  text: string;
  done: Done | null;
  error: { message: string; traceUrl: string | null } | null;
}

/** A chat: questions asked one after another in the same thread, oldest first.
 * Each new question carries the thread's last answered turns (followUpHistory); the R5 agent uses them to rewrite a
 * follow-up into a standalone question, the R3 pipeline ignores them (decision 2026-11-30). */
export interface Conversation {
  id: string;
  turns: Turn[];
  updatedAt: number; // epoch ms of the latest question
}
