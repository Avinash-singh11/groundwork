import { sourceMeta } from "@/lib/format";

/** "● Slack": a colour key plus the source name. Colour alone never carries the meaning. */
export function SourceBadge({ type }: { type: string }) {
  const { label, color } = sourceMeta(type);
  return (
    <span className="inline-flex items-center gap-1.5 text-[11.5px] font-medium text-muted">
      <span className="size-1.5 rounded-[2px]" style={{ backgroundColor: color }} />
      {label}
    </span>
  );
}
