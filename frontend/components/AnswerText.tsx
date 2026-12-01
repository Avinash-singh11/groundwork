"use client";

import { Fragment, useMemo } from "react";
import { answerBody } from "@/lib/evidence";
import { holdBackPartial, parseBlocks, parseInline, type Inline } from "@/lib/markdown";
import type { Source } from "@/lib/types";

interface Props {
  text: string;
  streaming: boolean;
  sources: Source[];
  activeDoc: string | null;
  onHoverDoc: (id: string | null) => void;
  onSelectDoc: (id: string) => void;
}

/** The answer with [dsid_...] citations shown as numbered chips; the number = the source's place in the list. */
export function AnswerText({ text, streaming, sources, activeDoc, onHoverDoc, onSelectDoc }: Props) {
  // R6: the EVIDENCE block of quotes is not answer text (the verified quotes are listed under the answer).
  const visible = streaming ? holdBackPartial(answerBody(text, true)) : answerBody(text);
  const blocks = useMemo(() => parseBlocks(visible), [visible]);
  const number = useMemo(() => new Map(sources.map((s, i) => [s.doc_id, i + 1])), [sources]);

  const renderInline = (pieces: Inline[]) =>
    pieces.map((p, i) => {
      if (p.kind === "text") return <Fragment key={i}>{p.text}</Fragment>;
      if (p.kind === "code")
        return (
          <code key={i} className="rounded-[4px] bg-subtle px-1 py-px font-mono text-[0.86em]">
            {p.text}
          </code>
        );
      if (p.kind === "bold")
        return (
          <strong key={i} className="font-semibold text-fg">
            {renderInline(p.children)}
          </strong>
        );
      return (
        <span key={i} className="ml-[3px] inline-flex gap-[3px] align-[1px]">
          {p.ids.map((id) => {
            const n = number.get(id);
            if (n === undefined)
              return (
                <span
                  key={id}
                  title={`${id}: not one of the retrieved sources`}
                  className="cite cursor-help border-dashed text-faint"
                >
                  ?
                </span>
              );
            return (
              <button
                key={id}
                type="button"
                className={`cite ${activeDoc === id ? "cite-active" : ""}`}
                onMouseEnter={() => onHoverDoc(id)}
                onMouseLeave={() => onHoverDoc(null)}
                onFocus={() => onHoverDoc(id)}
                onBlur={() => onHoverDoc(null)}
                onClick={() => onSelectDoc(id)}
                aria-label={`Source ${n}`}
              >
                {n}
              </button>
            );
          })}
        </span>
      );
    });

  return (
    <div className="answer text-[15px] leading-[1.7] text-fg/90">
      {blocks.map((b, i) => {
        const last = i === blocks.length - 1;
        const caret = streaming && last ? <span className="caret" aria-hidden /> : null;
        if (b.kind === "h")
          return (
            <h3 key={i} className="mt-6 mb-2 text-[13px] font-semibold tracking-tight text-fg">
              {renderInline(parseInline(b.text))}
              {caret}
            </h3>
          );
        if (b.kind === "p")
          return (
            <p key={i} className="mb-4">
              {renderInline(parseInline(b.text))}
              {caret}
            </p>
          );
        const List = b.kind === "ul" ? "ul" : "ol";
        return (
          <List key={i} className={`mb-4 space-y-1.5 pl-5 ${b.kind === "ul" ? "list-disc" : "list-decimal"} marker:text-faint`}>
            {b.items.map((item, j) => (
              <li key={j} className="pl-1">
                {renderInline(parseInline(item))}
                {last && j === b.items.length - 1 ? caret : null}
              </li>
            ))}
          </List>
        );
      })}
      {streaming && blocks.length === 0 ? <span className="caret" aria-hidden /> : null}
    </div>
  );
}
