import type { SourceType } from "./types";

export function fmtMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "—";
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(2)} s`;
}

export function fmtInt(n: number): string {
  return n.toLocaleString("en-US");
}

export function fmtCost(usd: number | null | undefined): string {
  if (usd === null || usd === undefined) return "—";
  return usd < 0.01 ? `$${usd.toFixed(4)}` : `$${usd.toFixed(3)}`;
}

/** dsid_6c4c1c875e704f09b4d791d64d7bc7e5 -> dsid_6c4c…c7e5 */
export function shortId(id: string): string {
  return id.length > 18 ? `${id.slice(0, 9)}…${id.slice(-4)}` : id;
}

export function timeAgo(ms: number, now = Date.now()): string {
  const s = Math.max(0, Math.round((now - ms) / 1000));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

export const SOURCE_META: Record<SourceType, { label: string; color: string }> = {
  slack: { label: "Slack", color: "#c2410c" },
  gmail: { label: "Gmail", color: "#b91c1c" },
  linear: { label: "Linear", color: "#4338ca" },
  google_drive: { label: "Drive", color: "#15803d" },
  hubspot: { label: "HubSpot", color: "#ea580c" },
  fireflies: { label: "Fireflies", color: "#be185d" },
  github: { label: "GitHub", color: "#52525b" },
  jira: { label: "Jira", color: "#1d4ed8" },
  confluence: { label: "Confluence", color: "#0e7490" },
};

export function sourceMeta(type: string): { label: string; color: string } {
  return SOURCE_META[type as SourceType] ?? { label: type, color: "#71717a" };
}

/** Corpus composition (dataset facts, verified: 511,962 documents). */
export const INDEX_SOURCES: { type: SourceType; docs: number }[] = [
  { type: "slack", docs: 285_605 },
  { type: "gmail", docs: 121_390 },
  { type: "linear", docs: 35_308 },
  { type: "google_drive", docs: 25_108 },
  { type: "hubspot", docs: 15_017 },
  { type: "fireflies", docs: 10_173 },
  { type: "github", docs: 8_052 },
  { type: "jira", docs: 6_120 },
  { type: "confluence", docs: 5_189 },
];
export const INDEX_TOTAL = 511_962;
