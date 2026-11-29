"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ask, AskError, checkHealth } from "@/lib/ask";
import { citedIds } from "@/lib/markdown";
import type { Turn } from "@/lib/types";
import { Composer, type ComposerHandle } from "./Composer";
import { EmptyState, IndexTable } from "./EmptyState";
import { Sidebar } from "./Sidebar";
import { SourcesPanel } from "./SourcesPanel";
import { type Health, TopBar } from "./TopBar";
import { TurnView } from "./TurnView";

const HISTORY_KEY = "groundwork.history.v1";
const HISTORY_MAX = 25;

/** The whole app: history on the left, the answer in the middle, its evidence on the right. */
export function Workspace() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [hoverDoc, setHoverDoc] = useState<string | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<string | null>(null);
  const [health, setHealth] = useState<Health>("checking");
  const [dark, setDark] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const composer = useRef<ComposerHandle>(null);
  const loaded = useRef(false);

  // History lives in this browser only (localStorage), loaded after the first render to match the server HTML.
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(HISTORY_KEY) ?? "[]") as Turn[];
      if (Array.isArray(saved)) setTurns(saved);
    } catch {
      /* corrupt history: start empty */
    }
    setDark(document.documentElement.classList.contains("dark"));
    loaded.current = true;
  }, []);

  useEffect(() => {
    if (!loaded.current) return;
    const finished = turns.filter((t) => t.status !== "searching" && t.status !== "answering");
    localStorage.setItem(HISTORY_KEY, JSON.stringify(finished.slice(0, HISTORY_MAX)));
  }, [turns]);

  useEffect(() => {
    const ctrl = new AbortController();
    const probe = async () => setHealth((await checkHealth(ctrl.signal)) ? "online" : "offline");
    probe();
    const timer = setInterval(probe, 30_000);
    return () => {
      ctrl.abort();
      clearInterval(timer);
    };
  }, []);

  // "/" focuses the question box (when not already typing somewhere).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (e.key === "/" && !t.closest("input, textarea, [contenteditable]")) {
        e.preventDefault();
        composer.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const update = useCallback((id: string, fn: (t: Turn) => Turn) => {
    setTurns((ts) => ts.map((t) => (t.id === id ? fn(t) : t)));
  }, []);

  const run = useCallback(
    async (question: string) => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      const id = crypto.randomUUID();
      const turn: Turn = {
        id,
        question,
        askedAt: Date.now(),
        status: "searching",
        sources: [],
        retrieveMs: null,
        text: "",
        done: null,
        error: null,
      };
      setTurns((ts) => [turn, ...ts]);
      setActiveId(id);
      setSelectedDoc(null);
      try {
        await ask(
          question,
          {
            onSources: (sources, retrieveMs) => update(id, (t) => ({ ...t, sources, retrieveMs, status: "answering" })),
            onToken: (piece) => update(id, (t) => ({ ...t, text: t.text + piece })),
            onDone: (done) => update(id, (t) => ({ ...t, done, status: "done" })),
            onError: (message, traceUrl) => update(id, (t) => ({ ...t, status: "error", error: { message, traceUrl } })),
          },
          ctrl.signal,
        );
      } catch (e) {
        if (ctrl.signal.aborted) update(id, (t) => ({ ...t, status: "stopped" }));
        else {
          const message = e instanceof AskError ? e.message : "Something went wrong while reading the answer.";
          update(id, (t) => ({ ...t, status: "error", error: { message, traceUrl: null } }));
        }
      } finally {
        if (abortRef.current === ctrl) abortRef.current = null;
      }
    },
    [update],
  );

  const stop = () => abortRef.current?.abort();
  const active = turns.find((t) => t.id === activeId) ?? null;
  const busy = active?.status === "searching" || active?.status === "answering";
  const cited = useMemo(() => {
    if (!active) return new Set<string>();
    const ids = new Set(active.sources.map((s) => s.doc_id));
    return new Set(citedIds(active.text).filter((id) => ids.has(id)));
  }, [active]);
  const activeDoc = hoverDoc ?? selectedDoc;

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("theme", next ? "dark" : "light");
  };

  const newQuestion = () => {
    setActiveId(null);
    setSelectedDoc(null);
    composer.current?.focus();
  };

  const sources = active ? (
    <SourcesPanel
      sources={active.sources}
      cited={cited}
      status={active.status}
      activeDoc={activeDoc}
      selectedDoc={selectedDoc}
      onHoverDoc={setHoverDoc}
    />
  ) : null;

  return (
    <div className="grid h-dvh grid-rows-[auto_minmax(0,1fr)]">
      <TopBar health={health} dark={dark} onToggleTheme={toggleTheme} />
      <div className="grid min-h-0 lg:grid-cols-[252px_minmax(0,1fr)_380px]">
        <Sidebar
          turns={turns}
          activeId={activeId}
          onSelect={(id) => {
            setActiveId(id);
            setSelectedDoc(null);
          }}
          onNew={newQuestion}
          onClear={() => {
            stop();
            setTurns([]);
            setActiveId(null);
          }}
        />

        <main className="flex min-h-0 flex-col">
          <div className="min-h-0 flex-1 overflow-y-auto">
            {active ? (
              <>
                <TurnView
                  turn={active}
                  activeDoc={activeDoc}
                  onHoverDoc={setHoverDoc}
                  onSelectDoc={(docId) => setSelectedDoc((cur) => (cur === docId ? null : docId))}
                />
                {/* Below the large breakpoint the evidence sits under the answer. */}
                <section className="mx-auto max-w-[720px] border-t border-line lg:hidden">
                  <h2 className="px-6 pt-5 text-[11px] font-medium tracking-[0.06em] text-faint uppercase">Sources</h2>
                  <div className="px-2">{sources}</div>
                </section>
              </>
            ) : (
              <EmptyState onAsk={run} />
            )}
          </div>
          <Composer ref={composer} busy={busy} onAsk={run} onStop={stop} />
        </main>

        <aside className="hidden min-h-0 flex-col border-l border-line bg-canvas lg:flex" aria-label="Evidence">
          <div className="flex h-10 shrink-0 items-center border-b border-line px-4">
            <h2 className="text-[11px] font-medium tracking-[0.06em] text-faint uppercase">
              {active ? "Evidence" : "What is indexed"}
            </h2>
          </div>
          {active ? (
            sources
          ) : (
            <div className="overflow-y-auto px-4 py-3">
              <IndexTable />
              <p className="mt-4 text-[12px] leading-relaxed text-faint">
                From EnterpriseRAG-Bench (Onyx, MIT license), a public benchmark of workplace documents.
              </p>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
