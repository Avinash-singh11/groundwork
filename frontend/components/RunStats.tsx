import { fmtCost, fmtInt, fmtMs } from "@/lib/format";
import type { Done } from "@/lib/types";
import { IconArrowUpRight } from "./icons";

/** The measured numbers for this one answer, straight from the `done` event. */
export function RunStats({ done }: { done: Done }) {
  const { timings, llm } = done;
  const cells: [string, string, string?][] = [
    ["Retrieval", fmtMs(timings.retrieve_ms), "Embed the question, BM25 + vector search, RRF fusion, fetch documents"],
    ["First token", fmtMs(timings.ttft_ms), "Time from the request until the first answer text (TTFT)"],
    ["Total", fmtMs(timings.total_ms)],
    [
      "Tokens in / out",
      `${fmtInt(llm.input_tokens)} / ${fmtInt(llm.output_tokens)}`,
      llm.cached_input_tokens ? `${fmtInt(llm.cached_input_tokens)} input tokens served from the provider's cache` : undefined,
    ],
    ["Cost", fmtCost(llm.cost_usd), "At the model's list price"],
  ];
  return (
    <section className="mt-8 rounded-md border border-line" aria-label="Run statistics">
      <dl className="grid grid-cols-2 divide-line sm:grid-cols-5 sm:divide-x">
        {cells.map(([label, value, hint]) => (
          <div key={label} className="px-3 py-2.5" title={hint}>
            <dt className="text-[10.5px] font-medium tracking-[0.06em] text-faint uppercase">{label}</dt>
            <dd className="mt-0.5 font-mono text-[13px] text-fg tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-line px-3 py-2 text-[11.5px] text-muted">
        <span className="font-mono">{llm.model ? llm.model.split("/").pop() : "no model call"}</span>
        <span className="text-faint">·</span>
        <span>{done.provider}</span>
        {done.route ? (
          <>
            <span className="text-faint">·</span>
            <span title={done.route.reason}>
              {done.route.path === "cache"
                ? `semantic cache hit (similarity ${done.cache?.similarity?.toFixed(3) ?? "?"})`
                : done.route.path === "agent"
                  ? "routed to the agent"
                  : "fast path"}
            </span>
          </>
        ) : null}
        {llm.fallback_from ? (
          <>
            <span className="text-faint">·</span>
            <span title={`${llm.fallback_from} failed; the backup model answered`}>backup model</span>
          </>
        ) : null}
        {llm.retries ? (
          <>
            <span className="text-faint">·</span>
            <span>
              {llm.retries} {llm.retries === 1 ? "retry" : "retries"}
            </span>
          </>
        ) : null}
        {done.trace_url ? (
          <a
            href={done.trace_url}
            target="_blank"
            rel="noreferrer"
            className="ml-auto inline-flex items-center gap-1 font-medium text-fg hover:text-accent"
          >
            View trace
            <IconArrowUpRight width={13} height={13} />
          </a>
        ) : null}
      </div>
    </section>
  );
}
