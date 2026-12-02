import type { TraceStep } from "./types";

/** Day 10 trace panel: plain-English names for the backend's step names (backend/groundwork/api/main.py). */
const LABELS: Record<string, string> = {
  "retrieve-documents": "Search documents",
  "embed-query": "Embed the question",
  "search-bm25": "Keyword search (BM25)",
  "search-vector": "Vector search (pgvector)",
  "fuse-rrf": "Merge the two lists (RRF)",
  "fetch-documents": "Fetch documents",
  "select-snippets": "Pick snippets",
  "generate-answer": "Write the answer",
  "retry-answer": "Rewrite the answer",
  "verify-answer": "Check the evidence",
  "check-quotes": "Exact-quote check",
  "judge-support": "Support judge",
  "cache-lookup": "Semantic cache lookup",
  "cache-store": "Save to the cache",
  "route-question": "Route the question",
};

export function stepLabel(name: string): string {
  if (LABELS[name]) return LABELS[name];
  const words = name.replace(/[-_]+/g, " ").trim();
  return words ? words[0].toUpperCase() + words.slice(1) : name;
}

export interface WaterfallRow {
  step: TraceStep;
  label: string;
  /** Bar position and width as % of the whole request (0-100). */
  left: number;
  width: number;
  running: boolean; // still open when the event was sent (no duration)
}

/** Lay the steps out as a waterfall: each bar starts where its step started and is as long as it took.
 * The scale is the end of the latest step (or totalMs when it is longer: the request's own work after the last step).
 * Steps without a duration are drawn to the end of the scale and flagged as running. Bars never get narrower
 * than 0.6% so a 1 ms step still shows. */
export function layoutWaterfall(steps: TraceStep[], totalMs?: number | null): { rows: WaterfallRow[]; scaleMs: number } {
  const ends = steps.map((s) => s.start_ms + (s.ms ?? 0));
  const scaleMs = Math.max(1, totalMs ?? 0, ...ends);
  const rows = steps.map((step) => {
    const running = step.ms === null || step.ms === undefined;
    const left = Math.min(100 - 0.6, (step.start_ms / scaleMs) * 100); // room for the minimum bar
    const raw = running ? 100 - left : ((step.ms as number) / scaleMs) * 100;
    const width = Math.max(0.6, Math.min(100 - left, raw));
    return { step, label: stepLabel(step.name), left, width, running };
  });
  return { rows, scaleMs };
}

/** The slowest step that has no children of its own: where the time went. */
export function slowestLeaf(steps: TraceStep[]): TraceStep | null {
  let best: TraceStep | null = null;
  steps.forEach((s, i) => {
    const next = steps[i + 1];
    const hasChild = next !== undefined && next.depth > s.depth;
    if (!hasChild && s.ms !== null && s.ms !== undefined && (best === null || s.ms > (best.ms ?? 0))) best = s;
  });
  return best;
}
