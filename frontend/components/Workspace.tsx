"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ask, AskError, checkHealth } from "@/lib/ask";
import { addTurn, followUpHistory, HISTORY_KEY, loadHistory, OLD_HISTORY_KEY, toSaved, updateTurn } from "@/lib/history";
import { citedIds } from "@/lib/markdown";
import type { Conversation, Turn } from "@/lib/types";
import { Composer, type ComposerHandle } from "./Composer";
import { EmptyState, IndexTable } from "./EmptyState";
import { Sidebar } from "./Sidebar";
import { SourcesPanel } from "./SourcesPanel";
import { type Health, TopBar } from "./TopBar";
import { TurnView } from "./TurnView";

/** The whole app: conversations on the left, the thread in the middle, the focused answer's evidence on the right. */
export function Workspace() {
  const [convs, setConvs] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [focusTurnId, setFocusTurnId] = useState<string | null>(null); // whose evidence the right panel shows
  const [hoverDoc, setHoverDoc] = useState<string | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<string | null>(null);
  const [health, setHealth] = useState<Health>("checking");
  const [dark, setDark] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const composer = useRef<ComposerHandle>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const loaded = useRef(false);

  // History lives in this browser only (localStorage), loaded after the first render to match the server HTML.
  useEffect(() => {
    setConvs(loadHistory(localStorage.getItem(HISTORY_KEY), localStorage.getItem(OLD_HISTORY_KEY)));
    setDark(document.documentElement.classList.contains("dark"));
    loaded.current = true;
  }, []);

  useEffect(() => {
    if (!loaded.current) return;
    localStorage.setItem(HISTORY_KEY, JSON.stringify(toSaved(convs)));
    localStorage.removeItem(OLD_HISTORY_KEY); // migrated into v2
  }, [convs]);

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
    setConvs((cs) => updateTurn(cs, id, fn));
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
      // A question asked inside an open conversation joins it; from the start page it opens a new one.
      // Its earlier answered turns go along, so the R5 agent can resolve a follow-up ("and who owns it?").
      const history = followUpHistory(convs.find((c) => c.id === activeConvId)?.turns ?? []);
      const convId = activeConvId ?? crypto.randomUUID();
      setConvs((cs) => addTurn(cs, convId, turn, () => convId).convs);
      setActiveConvId(convId);
      setFocusTurnId(id);
      setSelectedDoc(null);
      try {
        await ask(
          question,
          {
            onSources: (sources, retrieveMs) => update(id, (t) => ({ ...t, sources, retrieveMs, status: "answering" })),
            onToken: (piece) => update(id, (t) => ({ ...t, text: t.text + piece, status: "answering" })),
            onChecking: () => update(id, (t) => ({ ...t, status: "checking" })),
            // R6: the answer failed the evidence check; clear it, the retry streams in its place.
            onRetract: () =>
              update(id, (t) => ({ ...t, text: "", status: "answering", retracted: (t.retracted ?? 0) + 1 })),
            // R6: done.answer is the final text (failed sentences removed, or the refusal); other pipelines send none.
            onDone: (done) => update(id, (t) => ({ ...t, done, text: done.answer ?? t.text, status: "done" })),
            onError: (message, traceUrl, steps) =>
              update(id, (t) => ({ ...t, status: "error", error: { message, traceUrl, steps } })),
          },
          ctrl.signal,
          history,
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
    [activeConvId, convs, update],
  );

  const stop = () => abortRef.current?.abort();
  const conv = convs.find((c) => c.id === activeConvId) ?? null;
  const focused = conv ? (conv.turns.find((t) => t.id === focusTurnId) ?? conv.turns.at(-1) ?? null) : null;
  const last = conv?.turns.at(-1) ?? null;
  const busy = last?.status === "searching" || last?.status === "answering" || last?.status === "checking";
  const cited = useMemo(() => {
    if (!focused) return new Set<string>();
    const ids = new Set(focused.sources.map((s) => s.doc_id));
    return new Set(citedIds(focused.text).filter((id) => ids.has(id)));
  }, [focused]);
  const activeDoc = hoverDoc ?? selectedDoc;

  // A new question in the thread (or another conversation opened): bring the latest question into view, like a chat.
  const turnCount = conv?.turns.length ?? 0;
  useEffect(() => {
    const items = scroller.current?.querySelectorAll("[data-turn]");
    items?.[items.length - 1]?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [activeConvId, turnCount]);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("theme", next ? "dark" : "light");
  };

  const newChat = () => {
    setActiveConvId(null);
    setFocusTurnId(null);
    setSelectedDoc(null);
    composer.current?.focus();
  };

  const focusTurn = (id: string) => {
    if (id !== focused?.id) {
      setFocusTurnId(id);
      setSelectedDoc(null);
      setHoverDoc(null);
    }
  };

  const sources = focused ? (
    <SourcesPanel
      sources={focused.sources}
      cited={cited}
      status={focused.status}
      activeDoc={activeDoc}
      selectedDoc={selectedDoc}
      onHoverDoc={setHoverDoc}
    />
  ) : null;

  return (
    <div className="grid h-dvh grid-rows-[auto_minmax(0,1fr)]">
      <TopBar health={health} dark={dark} onToggleTheme={toggleTheme} onNewChat={conv ? newChat : null} />
      <div className="grid min-h-0 lg:grid-cols-[252px_minmax(0,1fr)_380px]">
        <Sidebar
          convs={convs}
          activeId={activeConvId}
          onSelect={(id) => {
            setActiveConvId(id);
            setFocusTurnId(null); // show the latest answer's evidence
            setSelectedDoc(null);
          }}
          onNew={newChat}
          onClear={() => {
            stop();
            setConvs([]);
            newChat();
          }}
        />

        <main className="flex min-h-0 flex-col">
          <div ref={scroller} className="min-h-0 flex-1 overflow-y-auto">
            {conv ? (
              <div className="pb-6">
                {conv.turns.map((t, i) => {
                  const isFocused = t.id === focused?.id;
                  return (
                    <div key={t.id} data-turn>
                      <TurnView
                        turn={t}
                        first={i === 0}
                        focused={isFocused}
                        canFocus={conv.turns.length > 1}
                        onFocus={() => focusTurn(t.id)}
                        activeDoc={isFocused ? activeDoc : null}
                        onHoverDoc={(d) => {
                          if (isFocused) setHoverDoc(d);
                        }}
                        onSelectDoc={(docId) => {
                          focusTurn(t.id);
                          setSelectedDoc((cur) => (isFocused && cur === docId ? null : docId));
                        }}
                      />
                      {/* Below the large breakpoint the evidence sits under the answer it belongs to. */}
                      {isFocused ? (
                        <section className="mx-auto max-w-[720px] border-t border-line lg:hidden">
                          <h2 className="px-6 pt-5 text-[11px] font-medium tracking-[0.06em] text-faint uppercase">
                            Sources
                          </h2>
                          <div className="px-2">{sources}</div>
                        </section>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            ) : (
              <EmptyState onAsk={run} />
            )}
          </div>
          <Composer ref={composer} busy={busy} followUp={conv !== null} onAsk={run} onStop={stop} />
        </main>

        <aside className="hidden min-h-0 flex-col border-l border-line bg-canvas lg:flex" aria-label="Evidence">
          <div className="flex h-10 shrink-0 items-center justify-between border-b border-line px-4">
            <h2 className="text-[11px] font-medium tracking-[0.06em] text-faint uppercase">
              {focused ? "Evidence" : "What is indexed"}
            </h2>
            {focused && conv && conv.turns.length > 1 ? (
              <span className="truncate pl-3 text-[11px] text-faint">
                question {conv.turns.indexOf(focused) + 1} of {conv.turns.length}
              </span>
            ) : null}
          </div>
          {focused ? (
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
