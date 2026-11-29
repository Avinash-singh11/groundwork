"use client";

import { useEffect, useRef, useState } from "react";
import { shortId } from "@/lib/format";
import type { Source, TurnStatus } from "@/lib/types";
import { IconCheck, IconCopy } from "./icons";
import { SourceBadge } from "./SourceBadge";

interface Props {
  sources: Source[];
  cited: Set<string>;
  status: TurnStatus;
  activeDoc: string | null;
  selectedDoc: string | null;
  onHoverDoc: (id: string | null) => void;
}

export function SourcesPanel({ sources, cited, status, activeDoc, selectedDoc, onHoverDoc }: Props) {
  const [citedOnly, setCitedOnly] = useState(false);
  const finished = status === "done";
  const shown = citedOnly ? sources.filter((s) => cited.has(s.doc_id)) : sources;

  if (status === "searching") {
    return (
      <div className="space-y-2.5 p-4" aria-busy>
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className="h-[104px] animate-pulse rounded-md border border-line bg-subtle/60" />
        ))}
      </div>
    );
  }
  if (sources.length === 0) {
    return <p className="p-4 text-[13px] text-muted">No sources were retrieved for this question.</p>;
  }

  return (
    <div className="flex min-h-0 flex-col">
      <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
        <div className="text-[12px] text-muted">
          <span className="font-medium text-fg">{cited.size}</span> cited of {sources.length} retrieved
        </div>
        <div className="flex rounded-md border border-line p-0.5 text-[11.5px]" role="group" aria-label="Filter sources">
          {[
            ["All", false],
            ["Cited", true],
          ].map(([label, value]) => (
            <button
              key={String(label)}
              type="button"
              onClick={() => setCitedOnly(value as boolean)}
              className={`rounded-[4px] px-2 py-0.5 ${citedOnly === value ? "bg-subtle text-fg" : "text-muted hover:text-fg"}`}
              aria-pressed={citedOnly === value}
            >
              {label as string}
            </button>
          ))}
        </div>
      </div>
      <ol className="min-h-0 flex-1 space-y-2.5 overflow-y-auto p-4">
        {shown.map((s) => (
          <SourceCard
            key={s.doc_id}
            source={s}
            n={sources.indexOf(s) + 1}
            cited={cited.has(s.doc_id)}
            dim={finished && !cited.has(s.doc_id)}
            active={activeDoc === s.doc_id}
            selected={selectedDoc === s.doc_id}
            onHover={onHoverDoc}
          />
        ))}
        {shown.length === 0 ? <li className="text-[13px] text-muted">The answer cites none of the sources yet.</li> : null}
      </ol>
    </div>
  );
}

/** Display only: drop Markdown marks (**bold**, ## headings) that docs carry. The API keeps the exact text. */
function plain(text: string): string {
  return text.replace(/\*\*|__/g, "").replace(/(^|\s)#{1,6}\s/g, "$1");
}

function SourceCard({
  source,
  n,
  cited,
  dim,
  active,
  selected,
  onHover,
}: {
  source: Source;
  n: number;
  cited: boolean;
  dim: boolean;
  active: boolean;
  selected: boolean;
  onHover: (id: string | null) => void;
}) {
  const ref = useRef<HTMLLIElement>(null);
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (selected) ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [selected]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(source.doc_id);
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    } catch {
      /* clipboard blocked: nothing to do */
    }
  };

  return (
    <li
      ref={ref}
      id={`source-${source.doc_id}`}
      onMouseEnter={() => onHover(source.doc_id)}
      onMouseLeave={() => onHover(null)}
      className={`rounded-md border bg-surface transition-[border-color,opacity] duration-150 ${
        active || selected ? "border-accent/60 ring-1 ring-accent/25" : "border-line hover:border-line-strong"
      } ${dim && !active ? "opacity-60 hover:opacity-100" : ""}`}
    >
      <div className="flex items-center gap-2.5 px-3 pt-2.5">
        <span
          className={`inline-flex h-[18px] min-w-[18px] items-center justify-center rounded-[4px] px-1 font-mono text-[11px] ${
            cited ? "bg-accent text-accent-fg" : "border border-line text-muted"
          }`}
          title={cited ? "Cited in the answer" : "Retrieved, not cited"}
        >
          {n}
        </span>
        <SourceBadge type={source.source_type} />
        <span
          className="ml-auto font-mono text-[10.5px] text-faint"
          title="Rank in the keyword (BM25) and vector result lists; RRF fuses the two"
        >
          BM25 {source.bm25_rank ?? "–"} · VEC {source.vector_rank ?? "–"}
        </span>
      </div>
      <h4 className="line-clamp-2 px-3 pt-1.5 text-[13px] leading-snug font-medium text-fg">
        {source.title || "Untitled"}
      </h4>
      {source.snippet ? (
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="mx-3 mt-2 block border-l-2 border-line pl-2.5 text-left text-[12.5px] leading-[1.55] text-muted hover:border-line-strong"
          aria-expanded={expanded}
          title={expanded ? "Show less" : "Show the full excerpt"}
        >
          <span className={expanded ? "" : "line-clamp-3"}>{plain(source.snippet)}</span>
        </button>
      ) : null}
      <div className="flex items-center justify-between px-3 pt-2 pb-2.5">
        <span className="font-mono text-[10.5px] text-faint" title={source.doc_id}>
          {shortId(source.doc_id)}
        </span>
        <button
          type="button"
          onClick={copy}
          className="inline-flex items-center gap-1 rounded-[4px] px-1 py-0.5 text-[11px] text-faint hover:bg-subtle hover:text-fg"
          aria-label="Copy document id"
        >
          {copied ? <IconCheck width={12} height={12} /> : <IconCopy width={12} height={12} />}
          {copied ? "Copied" : "Copy id"}
        </button>
      </div>
    </li>
  );
}
