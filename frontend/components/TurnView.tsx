"use client";

import type { ReactNode } from "react";
import { fmtInt, fmtMs, INDEX_TOTAL } from "@/lib/format";
import type { Turn } from "@/lib/types";
import { AnswerText } from "./AnswerText";
import { IconAlert, IconArrowUpRight, IconCheck } from "./icons";
import { RunStats } from "./RunStats";
import { TracePanel } from "./TracePanel";

interface Props {
  turn: Turn;
  first: boolean; // the conversation's opening question (a page title); follow-ups get a divider
  focused: boolean; // its evidence is the one shown in the side panel
  canFocus: boolean; // more than one question in the thread, so focus can move
  onFocus: () => void;
  activeDoc: string | null;
  onHoverDoc: (id: string | null) => void;
  onSelectDoc: (id: string) => void;
}

type StepState = "pending" | "running" | "done" | "failed";

/** One question in a thread: the pipeline steps, the streamed answer with citations, then the run statistics. */
export function TurnView({ turn, first, focused, canFocus, onFocus, activeDoc, onHoverDoc, onSelectDoc }: Props) {
  const { status } = turn;
  const searched: StepState = status === "searching" ? "running" : turn.retrieveMs !== null ? "done" : "failed";
  const answered: StepState =
    status === "searching"
      ? "pending"
      : status === "answering"
        ? "running"
        : status === "done" || status === "checking"
          ? "done"
          : turn.retrieveMs === null
            ? "pending"
            : "failed";
  // R6 guarded pipeline: the evidence check is a third step (other pipelines never send it).
  const guard = turn.done?.guardrails;
  const guarded = status === "checking" || guard !== undefined || (turn.retracted ?? 0) > 0;
  const checked: StepState =
    status === "checking"
      ? "running"
      : guard
        ? guard.outcome === "passed" || guard.outcome === "pruned"
          ? "done"
          : "failed"
        : status === "answering" || status === "searching"
          ? "pending"
          : "failed";
  const number = new Map(turn.sources.map((s, i) => [s.doc_id, i + 1]));

  return (
    <article
      className={`mx-auto w-full max-w-[720px] px-6 pb-10 ${first ? "pt-10" : "mt-2 border-t border-line pt-8"}`}
      aria-current={canFocus && focused ? "true" : undefined}
    >
      {canFocus ? (
        // Click a question to show its sources in the evidence panel.
        <button
          type="button"
          onClick={onFocus}
          className="group block w-full text-left"
          title={focused ? "Its sources are shown in the evidence panel" : "Show this answer's sources"}
        >
          <Question first={first}>{turn.question}</Question>
          <span
            className={`mt-1.5 inline-flex items-center gap-1.5 text-[11.5px] ${
              focused ? "text-accent" : "text-faint group-hover:text-muted"
            }`}
          >
            <span className={`size-1.5 rounded-full ${focused ? "bg-accent" : "border border-faint"}`} />
            {focused ? "Sources shown" : "Show sources"}
          </span>
        </button>
      ) : (
        <Question first={first}>{turn.question}</Question>
      )}

      <ol className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[12.5px]">
        <Step state={searched}>
          {searched === "running"
            ? `Searching ${fmtInt(INDEX_TOTAL)} documents`
            : searched === "done"
              ? `${turn.sources.length} ${turn.sources.length === 1 ? "source" : "sources"}`
              : "Search failed"}
          {turn.retrieveMs !== null ? <span className="ml-1.5 font-mono text-faint">{fmtMs(turn.retrieveMs)}</span> : null}
        </Step>
        <Step state={answered}>
          {answered === "running"
            ? "Writing answer"
            : answered === "done"
              ? "Answer"
              : answered === "failed"
                ? status === "stopped"
                  ? "Stopped"
                  : "Answer failed"
                : "Answer"}
        </Step>
        {guarded ? <Step state={checked}>{checkLabel(turn)}</Step> : null}
      </ol>
      {status === "answering" && turn.retracted ? (
        <p className="mt-3 text-[12.5px] text-muted">
          The first answer had a sentence its quotes did not support. Rewriting it once with that feedback.
        </p>
      ) : null}

      <div className="mt-7">
        {turn.text || status === "answering" ? (
          <AnswerText
            text={turn.text}
            streaming={status === "answering"}
            sources={turn.sources}
            activeDoc={activeDoc}
            onHoverDoc={onHoverDoc}
            onSelectDoc={onSelectDoc}
          />
        ) : status === "searching" ? (
          <div className="space-y-2.5" aria-hidden>
            <div className="h-3.5 w-[92%] animate-pulse rounded bg-subtle" />
            <div className="h-3.5 w-[84%] animate-pulse rounded bg-subtle" />
            <div className="h-3.5 w-[60%] animate-pulse rounded bg-subtle" />
          </div>
        ) : null}
      </div>

      {turn.done?.evidence && turn.done.evidence.length > 0 ? (
        <section className="mt-6" aria-label="Verified quotes">
          <h3 className="mb-2 text-[10.5px] font-medium tracking-[0.06em] text-faint uppercase">
            Verified quotes · found word for word in the source
          </h3>
          <ul className="space-y-2">
            {turn.done.evidence.map((e, i) => (
              <li key={i} className="flex items-start gap-2.5 text-[13px] leading-relaxed">
                <button
                  type="button"
                  className={`cite mt-[3px] shrink-0 ${activeDoc === e.doc_id ? "cite-active" : ""}`}
                  onMouseEnter={() => onHoverDoc(e.doc_id)}
                  onMouseLeave={() => onHoverDoc(null)}
                  onClick={() => onSelectDoc(e.doc_id)}
                  aria-label={`Source ${number.get(e.doc_id) ?? "?"}`}
                >
                  {number.get(e.doc_id) ?? "?"}
                </button>
                <blockquote className="border-l-2 border-line pl-3 text-fg/80">{e.quote}</blockquote>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {turn.error ? (
        <div className="mt-6 flex items-start gap-2.5 rounded-md border border-danger/30 bg-danger/[0.06] px-3.5 py-3 text-[13px]">
          <IconAlert className="mt-px shrink-0 text-danger" />
          <div className="flex-1 text-fg">{turn.error.message}</div>
          {turn.error.traceUrl ? (
            <a
              href={turn.error.traceUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex shrink-0 items-center gap-1 font-medium hover:text-accent"
            >
              Trace <IconArrowUpRight width={13} height={13} />
            </a>
          ) : null}
        </div>
      ) : null}
      {status === "stopped" ? <p className="mt-4 text-[12.5px] text-muted">You stopped this answer.</p> : null}

      {turn.done ? <RunStats done={turn.done} /> : null}
      {turn.done?.steps?.length ? (
        <TracePanel steps={turn.done.steps} totalMs={turn.done.timings.total_ms} traceUrl={turn.done.trace_url} />
      ) : turn.error?.steps?.length ? (
        <TracePanel steps={turn.error.steps} traceUrl={turn.error.traceUrl} />
      ) : null}
    </article>
  );
}

/** The R6 evidence check's step label: running, or what the guardrails did. */
function checkLabel(turn: Turn): string {
  const g = turn.done?.guardrails;
  if (!g) return turn.status === "checking" ? (turn.retracted ? "Checking the rewritten answer" : "Checking quotes") : "Quote check";
  if (g.outcome === "passed")
    return g.model_refused ? "Checked: not in the documents" : g.retried ? "Quotes verified after one rewrite" : "Quotes verified";
  if (g.outcome === "pruned")
    return `${g.sentences_removed} unsupported ${g.sentences_removed === 1 ? "sentence" : "sentences"} removed`;
  if (g.outcome === "refused") return "No verifiable evidence: refused";
  return "Not verified (checker unavailable)";
}

function Question({ first, children }: { first: boolean; children: ReactNode }) {
  const cls = "leading-snug font-semibold tracking-[-0.012em] text-fg text-balance";
  return first ? <h1 className={`text-[21px] ${cls}`}>{children}</h1> : <h2 className={`text-[18px] ${cls}`}>{children}</h2>;
}

function Step({ state, children }: { state: StepState; children: ReactNode }) {
  return (
    <li className={`flex items-center gap-2 ${state === "pending" ? "text-faint" : "text-muted"}`}>
      <span className="flex size-4 items-center justify-center">
        {state === "done" ? (
          <IconCheck width={14} height={14} className="text-ok" />
        ) : state === "running" ? (
          <span className="size-1.5 animate-ping rounded-full bg-accent" />
        ) : state === "failed" ? (
          <span className="size-1.5 rounded-full bg-danger" />
        ) : (
          <span className="size-1.5 rounded-full border border-faint" />
        )}
      </span>
      <span className={state === "running" ? "text-fg" : ""}>{children}</span>
    </li>
  );
}
