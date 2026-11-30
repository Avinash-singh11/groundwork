"use client";

import { timeAgo } from "@/lib/format";
import type { Conversation, Turn } from "@/lib/types";
import { IconPlus } from "./icons";

interface Props {
  convs: Conversation[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  onClear: () => void;
}

// Live configuration (decision 2026-11-29) and its measured retrieval quality
// (results/R3-hybrid-fixed-retrieval__20261125-093617: recall@10 0.670 on the fixed 100-question dev slice).
const CONFIG: [string, string][] = [
  ["Retrieval", "BM25 + vector, RRF"],
  ["Recall@10", "0.670 (dev 100)"],
  ["Embeddings", "bge-small-en-v1.5"],
  ["Store", "Postgres + pgvector"],
];

export function Sidebar({ convs, activeId, onSelect, onNew, onClear }: Props) {
  return (
    <aside className="hidden min-h-0 flex-col border-r border-line bg-canvas lg:flex">
      <div className="p-3">
        <button
          type="button"
          onClick={onNew}
          className="flex h-8 w-full items-center gap-2 rounded-md border border-line-strong bg-surface px-2.5 text-[13px] font-medium text-fg hover:bg-subtle"
        >
          <IconPlus width={14} height={14} />
          New chat
          <kbd className="ml-auto rounded-[4px] border border-line px-1 font-mono text-[10.5px] text-faint">/</kbd>
        </button>
      </div>

      <div className="flex items-center justify-between px-4 pt-2 pb-1.5">
        <h2 className="text-[11px] font-medium tracking-[0.06em] text-faint uppercase">History</h2>
        {convs.length > 0 ? (
          <button type="button" onClick={onClear} className="text-[11px] text-faint hover:text-fg">
            Clear
          </button>
        ) : null}
      </div>
      <nav className="min-h-0 flex-1 overflow-y-auto px-2 pb-3" aria-label="Conversation history">
        {convs.length === 0 ? (
          <p className="px-2 py-1 text-[12.5px] leading-relaxed text-faint">Your conversations appear here.</p>
        ) : (
          <ul className="space-y-px">
            {convs.map((c) => {
              const last = c.turns[c.turns.length - 1];
              return (
                <li key={c.id}>
                  <button
                    type="button"
                    onClick={() => onSelect(c.id)}
                    aria-current={c.id === activeId ? "true" : undefined}
                    className={`w-full rounded-md px-2 py-1.5 text-left ${
                      c.id === activeId ? "bg-subtle text-fg" : "text-muted hover:bg-subtle/60 hover:text-fg"
                    }`}
                  >
                    {/* A conversation is named after its first question, like a chat title. */}
                    <span className="line-clamp-2 text-[12.5px] leading-snug">{c.turns[0].question}</span>
                    <span className="mt-0.5 flex items-center gap-1.5 font-mono text-[10.5px] text-faint">
                      <StatusDot status={last.status} />
                      {timeAgo(c.updatedAt)}
                      {c.turns.length > 1 ? <> · {c.turns.length} questions</> : null}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </nav>

      <dl className="space-y-1 border-t border-line px-4 py-3 text-[11.5px]">
        {CONFIG.map(([k, v]) => (
          <div key={k} className="flex justify-between gap-3">
            <dt className="text-faint">{k}</dt>
            <dd className="truncate text-right font-mono text-muted">{v}</dd>
          </div>
        ))}
      </dl>
    </aside>
  );
}

function StatusDot({ status }: { status: Turn["status"] }) {
  const cls =
    status === "done"
      ? "bg-ok"
      : status === "error"
        ? "bg-danger"
        : status === "stopped"
          ? "bg-faint"
          : "animate-pulse bg-accent";
  return <span className={`size-1.5 rounded-full ${cls}`} />;
}
