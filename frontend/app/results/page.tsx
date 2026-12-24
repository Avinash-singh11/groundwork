import type { Metadata } from "next";
import type { ReactNode } from "react";
import data from "@/lib/results.json";
import { fmtCost, fmtMs } from "@/lib/format";

// Day 12: every number here comes from frontend/lib/results.json, written by evals/export_results.py from the run
// folders in results/ (metrics.json of each run). Nothing is typed in by hand.

export const metadata: Metadata = {
  title: "Results: Groundwork",
  description: "Accuracy, latency and cost of every experiment, measured on EnterpriseRAG-Bench.",
};

interface AnswerRow {
  folder: string;
  slice: string;
  n: number;
  answerer: string | null;
  pipeline: string;
  overall: number;
  correctness: number;
  completeness: number;
  p50_ms: number;
  p95_ms: number;
  ttft_p50_ms: number | null;
  cost_per_question: number | null;
  llm_calls: number | null;
  hardware: string | null;
  judge: string | null;
  label?: string;
}
interface Rung {
  rung: string;
  change: string;
  served: boolean;
  answers: AnswerRow | null;
  retrieval: { folder: string; recall_at_10: number | null; p50_ms: number; p95_ms: number } | null;
}
interface CacheCheck {
  folder: string;
  max_distinct_similarity?: number;
  threshold_in_code?: number;
  thresholds?: { threshold: number; false_hit_pairs: number; paraphrase_hit_rate: number }[];
  hits?: number;
  asked?: number;
  hit_latency_ms_p50?: number | null;
  same_questions_r7_latency_ms_p50?: number | null;
  latency_cut_p50?: number;
}
const results = data as unknown as {
  served: string;
  ladder: Rung[];
  models: AnswerRow[];
  golden: AnswerRow[];
  full?: AnswerRow[];
  cache: { threshold?: CacheCheck; replay?: CacheCheck };
};

const pct = (x: number | null | undefined) => (x === null || x === undefined ? "—" : x.toFixed(3));
const model = (id: string | null) => (id ? id.split("/").slice(1).join("/") : "—");
const REPO = "https://github.com/Avinash-singh11/groundwork/tree/main/results/";

export default function ResultsPage() {
  const answered = results.ladder.filter((r) => r.answers && r.answers.slice === "dev");
  const served = results.ladder.find((r) => r.served);
  const best = Math.max(...answered.map((r) => r.answers!.overall));
  const { threshold, replay } = results.cache;
  return (
    <div className="min-h-dvh bg-canvas">
      <header className="flex h-12 items-center gap-3 border-b border-line px-4">
        <a href="/" className="text-[14px] font-semibold tracking-[-0.01em] text-fg">
          Groundwork
        </a>
        <span className="text-faint">/</span>
        <span className="text-[13px] text-muted">Results</span>
        <a href="/" className="ml-auto text-[12.5px] font-medium text-muted hover:text-fg">
          Ask a question
        </a>
      </header>

      <main className="mx-auto max-w-[920px] px-6 pt-10 pb-20">
        <h1 className="text-[24px] font-semibold tracking-[-0.015em] text-fg">What each change did</h1>
        <p className="mt-2 max-w-[680px] text-[14px] leading-relaxed text-muted">
          One change per experiment, each measured on the same 100 benchmark questions (EnterpriseRAG-Bench dev slice,
          511,962 documents). Scores come from our own judge (the benchmark&apos;s published grading prompts on
          gpt-oss-120b), not the official leaderboard. Latency is per question, end to end: R0 was timed on a laptop, every
          later run through the API on the Oracle VM. Cost is at the model&apos;s list price.
        </p>

        {served?.answers ? (
          <dl className="mt-8 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-4">
            <Tile label="Live pipeline" value={`${served.rung} ${served.change.split(" ")[0]}`} hint={served.change} />
            <Tile label="Overall (dev 100)" value={pct(served.answers.overall)} hint="mean of correct × completeness" />
            <Tile label="Latency p50 / p95" value={`${fmtMs(served.answers.p50_ms)} / ${fmtMs(served.answers.p95_ms)}`} />
            <Tile label="Cost per question" value={fmtCost(served.answers.cost_per_question)} hint="list price" />
          </dl>
        ) : null}

        <Section title="Overall score by experiment" note="Dev slice, 100 questions. Higher is better. The live pipeline is marked.">
          <ScoreBars rows={answered} best={best} />
        </Section>

        <Section title="The ladder" note="Answer runs score whole answers; retrieval runs score only whether the right documents were found (recall@10).">
          <Table
            head={["Run", "Change", "Overall", "Correct", "Complete", "p50", "p95", "Cost / q", "Recall@10"]}
            rows={results.ladder.map((r) => [
              <span key="r" className="font-medium text-fg">
                {r.rung}
                {r.served ? <span className="ml-1.5 rounded bg-accent/15 px-1 py-px text-[10px] text-accent">live</span> : null}
              </span>,
              r.change,
              pct(r.answers?.overall),
              pct(r.answers?.correctness),
              pct(r.answers?.completeness),
              fmtMs(r.answers?.p50_ms ?? r.retrieval?.p50_ms),
              fmtMs(r.answers?.p95_ms ?? r.retrieval?.p95_ms),
              fmtCost(r.answers?.cost_per_question),
              pct(r.retrieval?.recall_at_10),
            ])}
            links={results.ladder.map((r) => r.answers?.folder ?? r.retrieval?.folder ?? null)}
          />
          <p className="mt-2 text-[12px] text-faint">
            Retrieval-only rungs show search latency; answer rungs show the whole request (search + answer).
          </p>
        </Section>

        {results.models.length > 1 ? (
          <Section title="Answer models compared (R8)" note="Same search (R3 hybrid), same prompt; only the answer model changes.">
            <Table
              head={["Answer model", "Overall", "Correct", "Complete", "First token p50", "p50", "p95", "Cost / q"]}
              rows={results.models.map((m) => [
                <span key="m" className="font-mono text-[12px] text-fg">{model(m.answerer)}</span>,
                pct(m.overall),
                pct(m.correctness),
                pct(m.completeness),
                fmtMs(m.ttft_p50_ms),
                fmtMs(m.p50_ms),
                fmtMs(m.p95_ms),
                fmtCost(m.cost_per_question),
              ])}
              links={results.models.map((m) => m.folder)}
            />
          </Section>
        ) : null}

        {results.full?.length ? (
          <Section
            title="Full benchmark (500 questions)"
            note="The live pipeline on all 500 EnterpriseRAG-Bench questions, scored by our own judge. The official score comes only from the benchmark maintainers."
          >
            <Table
              head={["Run", "Questions", "Overall", "Correct", "Complete", "p50", "p95", "Cost / q"]}
              rows={results.full.map((f) => [
                <span key="f" className="font-mono text-[12px] text-fg">{f.folder.split("__")[0]}</span>,
                String(f.n),
                pct(f.overall),
                pct(f.correctness),
                pct(f.completeness),
                fmtMs(f.p50_ms),
                fmtMs(f.p95_ms),
                fmtCost(f.cost_per_question),
              ])}
              links={results.full.map((f) => f.folder)}
            />
          </Section>
        ) : null}

        {results.golden.length ? (
          <Section
            title="Our own golden set"
            note="100 synthetic questions written by another model family from documents the benchmark never asks about; a hand-checked sample. Does the score hold on questions we never tuned on?"
          >
            <Table
              head={["Run", "Questions", "Overall", "Correct", "Complete", "p50", "p95"]}
              rows={results.golden.map((g) => [
                <span key="g" className="font-mono text-[12px] text-fg">{g.folder.split("__")[0]}</span>,
                String(g.n),
                pct(g.overall),
                pct(g.correctness),
                pct(g.completeness),
                fmtMs(g.p50_ms),
                fmtMs(g.p95_ms),
              ])}
              links={results.golden.map((g) => g.folder)}
            />
          </Section>
        ) : null}

        {threshold || replay ? (
          <Section title="Semantic cache" note="A question that means the same as one answered before gets the stored answer.">
            <ul className="space-y-1.5 text-[13.5px] leading-relaxed text-fg/90">
              {threshold?.thresholds ? (
                <li>
                  Threshold {threshold.threshold_in_code}: the two most similar different questions score{" "}
                  {threshold.max_distinct_similarity?.toFixed(3)}, so no false hits; reworded questions hit{" "}
                  {(
                    (threshold.thresholds.find((t) => t.threshold === threshold.threshold_in_code)?.paraphrase_hit_rate ?? 0) * 100
                  ).toFixed(0)}
                  % of the time.
                </li>
              ) : null}
              {replay?.hit_latency_ms_p50 ? (
                <li>
                  A cache hit answers in {fmtMs(replay.hit_latency_ms_p50)} (p50) instead of{" "}
                  {fmtMs(replay.same_questions_r7_latency_ms_p50)} for the same questions answered fresh ({replay.hits}/
                  {replay.asked} hits).
                </li>
              ) : null}
            </ul>
          </Section>
        ) : null}

        <p className="mt-12 text-[12px] leading-relaxed text-faint">
          Every row links to its run folder (command, config, prompts, per-question results). Own judge = the
          benchmark&apos;s grading prompts on cerebras/gpt-oss-120b; the official score comes only from the benchmark
          maintainers. Answer model: gemini-3.5-flash-lite on Google AI Studio&apos;s free tier unless a row says otherwise.
        </p>
      </main>
    </div>
  );
}

function Tile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="bg-canvas px-4 py-3" title={hint}>
      <dt className="text-[10.5px] font-medium tracking-[0.06em] text-faint uppercase">{label}</dt>
      <dd className="mt-1 font-mono text-[17px] text-fg tabular-nums">{value}</dd>
    </div>
  );
}

function Section({ title, note, children }: { title: string; note: string; children: ReactNode }) {
  return (
    <section className="mt-12">
      <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-fg">{title}</h2>
      <p className="mt-1 mb-4 text-[13px] text-muted">{note}</p>
      {children}
    </section>
  );
}

/** One series: a horizontal bar per experiment, length = overall score on a 0-1 axis. Hover shows the details. */
function ScoreBars({ rows, best }: { rows: Rung[]; best: number }) {
  return (
    <figure>
      <div className="space-y-2">
        {rows.map((r) => {
          const a = r.answers!;
          return (
            <div
              key={r.rung}
              className="group grid grid-cols-[minmax(0,15rem)_1fr_3.5rem] items-center gap-3 text-[13px]"
              title={`${r.rung}: ${r.change}\noverall ${pct(a.overall)} · correct ${pct(a.correctness)} · complete ${pct(a.completeness)}\np50 ${fmtMs(a.p50_ms)} · p95 ${fmtMs(a.p95_ms)}`}
            >
              <span className="truncate text-muted">
                <span className="mr-2 font-medium text-fg">{r.rung}</span>
                {r.change}
              </span>
              <span className="relative h-5 rounded-sm bg-subtle">
                <span
                  className={`absolute inset-y-0 left-0 rounded-r-[4px] ${r.served ? "bg-accent" : "bg-fg/30"} group-hover:opacity-80`}
                  style={{ width: `${a.overall * 100}%` }}
                />
              </span>
              <span className={`text-right font-mono tabular-nums ${a.overall === best ? "font-semibold text-fg" : "text-muted"}`}>
                {pct(a.overall)}
              </span>
            </div>
          );
        })}
      </div>
      <div className="mt-2 grid grid-cols-[minmax(0,15rem)_1fr_3.5rem] gap-3 font-mono text-[10.5px] text-faint">
        <span />
        <span className="flex justify-between">
          <span>0</span>
          <span>0.5</span>
          <span>1.0</span>
        </span>
        <span />
      </div>
      <figcaption className="mt-2 text-[12px] text-faint">
        <span className="mr-1 inline-block size-2 rounded-sm bg-accent align-middle" /> live pipeline ·{" "}
        <span className="mr-1 inline-block size-2 rounded-sm bg-fg/30 align-middle" /> measured, not served
      </figcaption>
    </figure>
  );
}

function Table({ head, rows, links }: { head: string[]; rows: ReactNode[][]; links: (string | null)[] }) {
  return (
    <div className="overflow-x-auto rounded-md border border-line">
      <table className="w-full text-left text-[12.5px]">
        <thead className="border-b border-line bg-subtle text-[10.5px] tracking-[0.05em] text-faint uppercase">
          <tr>
            {head.map((h, i) => (
              <th key={h} className={`px-3 py-2 font-medium whitespace-nowrap ${i > 1 ? "text-right" : ""}`}>
                {h}
              </th>
            ))}
            <th className="px-3 py-2" />
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((cells, r) => (
            <tr key={r} className="hover:bg-subtle/60">
              {cells.map((c, i) => (
                <td key={i} className={`px-3 py-2 ${i > 1 ? "text-right font-mono whitespace-nowrap tabular-nums text-fg/90" : "text-muted"}`}>
                  {c}
                </td>
              ))}
              <td className="px-3 py-2 text-right whitespace-nowrap">
                {links[r] ? (
                  <a href={REPO + links[r]} target="_blank" rel="noreferrer" className="text-[11.5px] text-muted hover:text-accent">
                    run ↗
                  </a>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
