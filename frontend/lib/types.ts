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

/** Day 10 trace panel: one traced step of the request (backend Timeline), times in ms since the request began. */
export interface TraceStep {
  name: string; // e.g. "search-bm25", "generate-answer"
  type: string; // Langfuse observation type: span, retriever, generation, embedding, guardrail
  depth: number; // 1 = a top-level step, 2 = inside it, ...
  start_ms: number;
  ms: number | null; // null = still running when the event was sent
  model?: string;
  tokens?: number;
  cost_usd?: number | null;
  level?: "WARNING" | "ERROR";
  status?: string;
}

/** The `done` event. */
export interface Done {
  document_ids: string[]; // cited ids, first-cited order, only ids the model was given
  timings: { retrieve_ms: number | null; ttft_ms: number | null; total_ms: number }; // retrieve null = cache hit
  provider: string;
  llm: {
    model: string | null; // null = answered from the semantic cache (no model call)
    input_tokens: number;
    cached_input_tokens: number;
    output_tokens: number;
    cost_usd: number | null; // list price
    retries: number;
    calls?: number; // model calls behind this answer (agent: rewrite + planning + answer; totals above cover all)
    fallback_from?: string; // R7: this model failed, the backup model answered
  };
  /** Day 10: every traced step, for the trace panel. */
  steps?: TraceStep[];
  /** R7 fast pipeline only: which path answered and what the semantic cache did. */
  route?: { path: "fast" | "agent" | "cache"; reason: string; model: string | null; error: string | null };
  cache?: {
    enabled: boolean;
    hit: boolean;
    best_similarity?: number | null;
    similarity?: number;
    cached_question?: string;
    stored?: boolean;
    error?: string;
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
  /** Only from the R6 guarded pipeline: the final answer text (it can differ from the streamed text when failed
   * sentences were removed), the verified quotes of the cited documents, and the guardrails record. */
  answer?: string;
  evidence?: { doc_id: string; quote: string }[];
  guardrails?: Guardrails;
  trace_url: string | null;
}

/** R6: what the guardrails did with this answer (backend/groundwork/api/main.py guarded_answer_events). */
export interface Guardrails {
  outcome: "passed" | "pruned" | "refused" | "unverified";
  attempts: number;
  retried: boolean;
  passed_first: boolean | null;
  passed_final: boolean | null;
  model_refused: boolean;
  quotes: number;
  quotes_found: number;
  sentences: number;
  sentences_supported: number;
  sentences_failed: number;
  sentences_removed: number;
  verifier_error: string | null;
  verify_ms: number;
}

// "checking" = R6: the answer text is complete and the evidence check is running.
export type TurnStatus = "searching" | "answering" | "checking" | "done" | "error" | "stopped";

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
  error: { message: string; traceUrl: string | null; steps?: TraceStep[] } | null;
  retracted?: number; // R6: answers withdrawn after a failed evidence check (0 or 1)
}

/** A chat: questions asked one after another in the same thread, oldest first.
 * Each new question carries the thread's last answered turns (followUpHistory); the R5 agent uses them to rewrite a
 * follow-up into a standalone question, the R3 pipeline ignores them (decision 2026-11-30). */
export interface Conversation {
  id: string;
  turns: Turn[];
  updatedAt: number; // epoch ms of the latest question
}
