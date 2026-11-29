import { fmtInt, INDEX_SOURCES, INDEX_TOTAL } from "@/lib/format";
import { SourceBadge } from "./SourceBadge";

// Real benchmark questions (EnterpriseRAG-Bench test set) that the R0 baseline answered fully correctly
// (results/R0-bm25__20261123-074058), one per source type shown.
const EXAMPLES: { source: string; question: string }[] = [
  {
    source: "confluence",
    question:
      "For regulated customer private VPC deployments, what is the tenant-facing monthly availability target for the inference endpoint?",
  },
  {
    source: "slack",
    question:
      "In a recent GPU incident in us-east after a driver update, what load balancer network setting change was suspected as contributing to the NCCL watchdog timeouts and Xid errors?",
  },
  {
    source: "hubspot",
    question:
      "What documents did Silver Birch ScribeCo say they needed from us before they could proceed with using real customer data in their trial?",
  },
  {
    source: "gmail",
    question:
      "For the European customer kickoff scheduled the morning of Dec 21, who is assigned as the standby person to handle operational issues during the hands-on portion?",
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
