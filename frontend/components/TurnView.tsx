"use client";

import type { ReactNode } from "react";
import { fmtInt, fmtMs, INDEX_TOTAL } from "@/lib/format";
import type { Turn } from "@/lib/types";
import { AnswerText } from "./AnswerText";
import { IconAlert, IconArrowUpRight, IconCheck } from "./icons";
import { RunStats } from "./RunStats";

interface Props {
  turn: Turn;
  activeDoc: string | null;
  onHoverDoc: (id: string | null) => void;
  onSelectDoc: (id: string) => void;
}

type StepState = "pending" | "running" | "done" | "failed";

/** One question: the pipeline steps, the streamed answer with citations, then the run statistics. */
export function TurnView({ turn, activeDoc, onHoverDoc, onSelectDoc }: Props) {
  const { status } = turn;
  const searched: StepState = status === "searching" ? "running" : turn.retrieveMs !== null ? "done" : "failed";
  const answered: StepState =
    status === "searching"
      ? "pending"
      : status === "answering"
        ? "running"
        : status === "done"
          ? "done"
          : turn.retrieveMs === null
            ? "pending"
            : "failed";

  return (
    <article className="mx-auto w-full max-w-[720px] px-6 pt-10 pb-12">
      <h1 className="text-[21px] leading-snug font-semibold tracking-[-0.012em] text-fg text-balance">{turn.question}</h1>

      <ol className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[12.5px]">
        <Step state={searched}>
          {searched === "running"
            ? `Searching ${fmtInt(INDEX_TOTAL)} documents`
            : searched === "done"
              ? `${turn.sources.length} sources`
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
      </ol>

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
    </article>
  );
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
