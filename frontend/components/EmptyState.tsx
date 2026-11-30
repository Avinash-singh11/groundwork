import { fmtInt, INDEX_SOURCES, INDEX_TOTAL } from "@/lib/format";
import { SourceBadge } from "./SourceBadge";

// Real benchmark questions (EnterpriseRAG-Bench test set), one per source type shown. Chosen because the LIVE
// configuration handles them: R3 hybrid ranks the expected document 1st or 2nd
// (results/R3-hybrid-fixed-retrieval__20261125-093617), R0 answered them fully correctly
// (results/R0-bm25__20261123-074058), and each was asked on the live link on 2026-11-30 and matched the gold answer
// with a citation. They are examples, not a sample: the measured overall numbers are in the README.
const EXAMPLES: { source: string; question: string }[] = [
  {
    source: "hubspot", // qst_0120
    question:
      "What documents did Silver Birch ScribeCo say they needed from us before they could proceed with using real customer data in their trial?",
  },
  {
    source: "gmail", // qst_0281
    question:
      "In the GPU reservation proposal for a pharma company with nightly model scoring and some real time triage traffic, what was the estimated cache warmup cost expressed in token hours for the smallest configuration?",
  },
  {
    source: "google_drive", // qst_0141
    question:
      "What was the target goal for average router queue time for very short token sequences, compared to the baseline of 28 ms, in the weekly sprint anchor about reducing staging inference queuing latency?",
  },
  {
    source: "jira", // qst_0080
    question:
      "What was the low-risk mitigation plan for BrightHealth AI to reduce recurring tail-latency spikes after enabling aggressive per-tenant batching, prefix cache prefetch, and a fast quantization profile, including the small initial traffic split to a stable profile?",
  },
];

export function EmptyState({ onAsk }: { onAsk: (q: string) => void }) {
  return (
    <div className="mx-auto w-full max-w-[720px] px-6 pt-16 pb-12">
      <h1 className="text-[21px] font-semibold tracking-[-0.012em] text-fg">Ask the company&apos;s knowledge base</h1>
      <p className="mt-2 max-w-[560px] text-[14px] leading-relaxed text-muted">
        Answers come only from {fmtInt(INDEX_TOTAL)} Slack threads, emails, tickets, documents, CRM notes and meeting
        transcripts. Every claim is linked to the document it came from.
      </p>
      <p className="mt-3 max-w-[560px] text-[13px] leading-relaxed text-faint">
        The documents are the workspace of a fictional AI-infrastructure company (a public benchmark), so ask about its
        customers, incidents, projects and decisions. Specific questions work best: name the customer, system or
        meeting you mean. If the documents don&apos;t contain the answer, it says so instead of guessing.
      </p>

      <h2 className="mt-10 mb-2 text-[11px] font-medium tracking-[0.06em] text-faint uppercase">Try a question</h2>
      <ul className="divide-y divide-line overflow-hidden rounded-md border border-line bg-surface">
        {EXAMPLES.map((ex) => (
          <li key={ex.question}>
            <button
              type="button"
              onClick={() => onAsk(ex.question)}
              className="group flex w-full items-start gap-3 px-3.5 py-3 text-left hover:bg-subtle/70"
            >
              <span className="w-[86px] shrink-0 pt-px">
                <SourceBadge type={ex.source} />
              </span>
              <span className="text-[13.5px] leading-snug text-fg/85 group-hover:text-fg">{ex.question}</span>
            </button>
          </li>
        ))}
      </ul>

      <h2 className="mt-10 mb-2 text-[11px] font-medium tracking-[0.06em] text-faint uppercase lg:hidden">
        What is indexed
      </h2>
      <div className="lg:hidden">
        <IndexTable />
      </div>
    </div>
  );
}

/** Documents per source in the index. */
export function IndexTable() {
  return (
    <table className="w-full text-[12.5px]">
      <tbody className="divide-y divide-line">
        {INDEX_SOURCES.map((s) => (
          <tr key={s.type}>
            <td className="py-1.5">
              <SourceBadge type={s.type} />
            </td>
            <td className="py-1.5 text-right font-mono text-fg tabular-nums">{fmtInt(s.docs)}</td>
            <td className="w-14 py-1.5 text-right font-mono text-faint tabular-nums">
              {((100 * s.docs) / INDEX_TOTAL).toFixed(1)}%
            </td>
          </tr>
        ))}
        <tr>
          <td className="pt-2 text-[12px] font-medium text-fg">Total</td>
          <td className="pt-2 text-right font-mono font-medium text-fg tabular-nums">{fmtInt(INDEX_TOTAL)}</td>
          <td />
        </tr>
      </tbody>
    </table>
  );
}
