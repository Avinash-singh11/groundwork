// Turns the model's answer text into blocks (paragraphs, lists, headings) and inline pieces (text, bold, code,
// citations). Deliberately small: the answer prompt produces plain prose, short lists and [dsid_...] citations,
// and a full Markdown library would still need custom code for the citations.

const ID = String.raw`dsid_[0-9a-f]{32}`;
/** One citation group: [dsid_x] or [dsid_x, dsid_y] (the model writes both). */
const CITE = String.raw`\[\s*${ID}(?:\s*[,;]\s*${ID})*\s*\]`;
const ID_RE = new RegExp(ID, "g");
// Whitespace before a citation is dropped so the chip sits right after the word it supports.
const INLINE_RE = new RegExp(String.raw`\s*(${CITE})|\*\*([^*]+)\*\*|` + "`([^`]+)`", "g");
const PARTIAL_RE = /^\[[\sdsid_0-9a-f,;]*$/;

export type Inline =
  | { kind: "text"; text: string }
  | { kind: "bold"; children: Inline[] }
  | { kind: "code"; text: string }
  | { kind: "cite"; ids: string[] };

export type Block =
  | { kind: "p"; text: string }
  | { kind: "h"; text: string }
  | { kind: "ul" | "ol"; items: string[] };

/** All doc ids cited in the text, first-cited order, no repeats. */
export function citedIds(text: string): string[] {
  return [...new Set(text.match(ID_RE) ?? [])];
}

/**
 * While the answer streams, a citation arrives in pieces ("[dsid_3f" ... "a1]"). Hide an unfinished one at the
 * end of the text until its "]" arrives, so a half id never flashes on screen.
 */
export function holdBackPartial(text: string): string {
  const i = text.lastIndexOf("[");
  if (i === -1) return text;
  const tail = text.slice(i);
  if (tail.length < 400 && PARTIAL_RE.test(tail)) return text.slice(0, i).replace(/\s+$/, "");
  return text;
}

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  for (const m of text.matchAll(INLINE_RE)) {
    const at = m.index ?? 0;
    if (at > last) out.push({ kind: "text", text: text.slice(last, at) });
    if (m[1]) {
      const ids = m[1].match(ID_RE) ?? [];
      const prev = out[out.length - 1];
      if (prev && prev.kind === "cite") prev.ids = [...new Set([...prev.ids, ...ids])]; // [a][b] -> one group
      else out.push({ kind: "cite", ids: [...new Set(ids)] });
    } else if (m[2] !== undefined) {
      out.push({ kind: "bold", children: parseInline(m[2]) });
    } else {
      out.push({ kind: "code", text: m[3] });
    }
    last = at + m[0].length;
  }
  if (last < text.length) out.push({ kind: "text", text: text.slice(last) });
  return out;
}

export function parseBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  let para: string[] = [];
  const flush = () => {
    if (para.length > 0) blocks.push({ kind: "p", text: para.join(" ") });
    para = [];
  };
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) {
      flush();
      continue;
    }
    const heading = /^#{1,6}\s+(.*)$/.exec(line);
    const bullet = /^[-*•]\s+(.*)$/.exec(line);
    const numbered = /^\d+[.)]\s+(.*)$/.exec(line);
    const prev = blocks[blocks.length - 1];
    if (heading) {
      flush();
      blocks.push({ kind: "h", text: heading[1] });
    } else if (bullet || numbered) {
      flush();
      const kind = bullet ? "ul" : "ol";
      const item = (bullet ?? numbered)![1];
      if (prev && prev.kind === kind) prev.items.push(item);
      else blocks.push({ kind, items: [item] });
    } else if (para.length === 0 && prev && prev.kind !== "p" && prev.kind !== "h" && /^\s/.test(raw)) {
      prev.items[prev.items.length - 1] += " " + line; // indented line = continues the list item
    } else {
      para.push(line);
    }
  }
  flush();
  return blocks;
}
