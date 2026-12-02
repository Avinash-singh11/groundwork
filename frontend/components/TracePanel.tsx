import { fmtCost, fmtInt, fmtMs } from "@/lib/format";
import { layoutWaterfall, slowestLeaf, stepLabel } from "@/lib/trace";
import type { TraceStep } from "@/lib/types";
import { IconArrowUpRight } from "./icons";

/** Day 10: where this answer's time went, as a waterfall of the traced steps (sent in the `done` / `error` event).
 * Model calls are drawn in the accent colour, everything else in grey; a failed step is red. The full trace, with
 * inputs and outputs, stays one click away in Langfuse. */
export function TracePanel({ steps, totalMs, traceUrl }: { steps: TraceStep[]; totalMs?: number | null; traceUrl: string | null }) {
  if (!steps.length) return null;
  const { rows, scaleMs } = layoutWaterfall(steps, totalMs);
  const slowest = slowestLeaf(steps);
  const models = steps.filter((s) => s.type === "generation").length;
  return (
    <details className="group mt-3 rounded-md border border-line">
      <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2 text-[12px] text-muted select-none hover:text-fg">
        <span className="inline-block w-3 text-faint transition-transform group-open:rotate-90">›</span>
        <span className="font-medium text-fg">Trace</span>
        <span>
          {steps.length} steps · {models} model {models === 1 ? "call" : "calls"}
          {slowest ? ` · slowest: ${stepLabel(slowest.name)} (${fmtMs(slowest.ms)})` : ""}
        </span>
      </summary>
      <div className="border-t border-line px-3 pt-2 pb-3">
        <div className="mb-1.5 flex justify-between font-mono text-[10.5px] text-faint tabular-nums">
          <span>0</span>
          <span>{fmtMs(scaleMs / 2)}</span>
          <span>{fmtMs(scaleMs)}</span>
        </div>
        <ol className="space-y-1" aria-label="Pipeline steps, in start order">
          {rows.map(({ step, label, left, width, running }, i) => {
            const failed = step.level === "ERROR";
            const bar = failed ? "bg-danger" : step.type === "generation" ? "bg-accent" : "bg-fg/35";
            const detail = [
              step.model,
              step.tokens ? `${fmtInt(step.tokens)} tokens` : null,
              step.cost_usd !== undefined && step.cost_usd !== null ? fmtCost(step.cost_usd) : null,
              step.status ? step.status : null,
            ]
              .filter(Boolean)
              .join(" · ");
            return (
              <li key={i} className="grid grid-cols-[minmax(0,13rem)_1fr_4.5rem] items-center gap-2 text-[12px]" title={detail || undefined}>
                <span
                  className={`truncate ${step.depth > 1 ? "text-muted" : "text-fg"} ${step.level === "WARNING" ? "text-danger/80" : ""}`}
                  style={{ paddingLeft: `${(step.depth - 1) * 0.75}rem` }}
                >
                  {label}
                </span>
                <span className="relative h-2.5 rounded-sm bg-subtle">
                  <span
                    className={`absolute inset-y-0 rounded-sm ${bar} ${running ? "opacity-50" : ""}`}
                    style={{ left: `${left}%`, width: `${width}%` }}
                  />
                </span>
                <span className="text-right font-mono text-[11.5px] text-muted tabular-nums">
                  {running ? "running" : fmtMs(step.ms)}
                </span>
              </li>
            );
          })}
        </ol>
        <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-faint">
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block size-2 rounded-sm bg-accent" /> model call
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block size-2 rounded-sm bg-fg/35" /> search, code
          </span>
          <span>Hover a step for model, tokens and cost.</span>
          {traceUrl ? (
            <a href={traceUrl} target="_blank" rel="noreferrer" className="ml-auto inline-flex items-center gap-1 font-medium text-fg hover:text-accent">
              Full trace in Langfuse <IconArrowUpRight width={12} height={12} />
            </a>
          ) : null}
        </div>
      </div>
    </details>
  );
}
