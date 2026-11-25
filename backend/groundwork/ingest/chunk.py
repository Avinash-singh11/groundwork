"""Split EnterpriseRAG-Bench documents into chunks for embedding.

Two strategies, one per ladder run:
  fixed  (R1): token windows of MAX_TOKENS with OVERLAP tokens shared between neighbours.
  source (R2): cut along each source's natural edges (emails, messages, transcript turns,
               "field:" sections, headings, paragraphs), then pack whole units up to MAX_TOKENS.

Token counts use the embedding model's own tokenizer, so a chunk never gets silently cut by the model.
MAX_TOKENS is 400, not 512: the title is prepended at embedding time and must still fit in 512.

Output: one Parquet file, one row per chunk. `doc_row` is the document's row number in the dataset
Parquet; it is the real key, because doc_id is not unique (4 ids are reused for 2 docs each).

Usage: python backend/groundwork/ingest/chunk.py --strategy fixed|source [--limit N] [--out PATH]
"""
import argparse
import ast
import re
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from tokenizers import Tokenizer

DOCS = Path("data/EnterpriseRAG-Bench/data/documents/test.parquet")
TOKENIZER = "BAAI/bge-small-en-v1.5"
MAX_TOKENS = 400
OVERLAP = 50  # fixed strategy only
MIN_TOKENS = 100  # source strategy: a new section starts a new chunk only once the current one is this big
BATCH = 2_000

# Section headers: "description:" / "Meeting header:" alone on a line, or a line underlined with --- / ===,
# or a markdown heading.
FIELD_RE = re.compile(r"^[A-Za-z][A-Za-z _/&()-]{0,40}:\s*$")
UNDERLINE_RE = re.compile(r"^\s*[-=]{3,}\s*$")
MD_HEADING_RE = re.compile(r"^#{1,6}\s+\S")

SCHEMA = pa.schema([
    ("chunk_id", pa.string()),      # "<doc_row>-<chunk_index>"
    ("doc_row", pa.int64()),
    ("doc_id", pa.string()),
    ("source_type", pa.string()),
    ("title", pa.string()),
    ("section", pa.string()),       # heading the chunk sits under ("" if none)
    ("chunk_index", pa.int32()),
    ("text", pa.string()),
    ("n_tokens", pa.int32()),
])


def normalize(text: str) -> str:
    """Some docs store newlines as the two characters backslash + n (gmail even double-escaped).
    Turn them into real newlines so paragraph and line boundaries can be seen."""
    text = (text or "").replace("\r\n", "\n")
    for esc in ("\\\\n", "\\n"):
        text = text.replace(esc, "\n")
    return text


class Counter:
    """Token counting and token-window splitting with the embedding model's tokenizer."""

    def __init__(self, name: str):
        self.tok = Tokenizer.from_file(name) if name.endswith(".json") else Tokenizer.from_pretrained(name)
        self.tok.no_truncation()
        self.tok.no_padding()

    def counts(self, texts: list[str]) -> list[int]:
        return [len(e.ids) for e in self.tok.encode_batch(texts, add_special_tokens=False)]

    def windows(self, text: str, size: int, overlap: int) -> list[str]:
        """Split text into windows of `size` tokens; each window is an exact substring of text."""
        offs = self.tok.encode(text, add_special_tokens=False).offsets
        if len(offs) <= size:
            return [text.strip()] if text.strip() else []
        out, step = [], size - overlap
        for start in range(0, len(offs), step):
            end = min(start + size, len(offs))
            out.append(text[offs[start][0]: offs[end - 1][1]])
            if end == len(offs):
                break
        return out


# ---------- fixed (R1) ----------

def chunk_fixed(text: str, counter: Counter) -> list[tuple[str, str]]:
    return [("", w) for w in counter.windows(normalize(text), MAX_TOKENS, OVERLAP)]


# ---------- source-aware (R2) ----------

def split_emails(text: str) -> list[str]:
    """Gmail docs are a Python list literal of emails: "['From: ...', 'From: ...']"."""
    s = text.strip()
    if s.startswith("[") and s.endswith("]"):
        try:
            items = ast.literal_eval(s)
            if isinstance(items, list) and all(isinstance(x, str) for x in items):
                return [normalize(x) for x in items if x.strip()]
        except (ValueError, SyntaxError):
            pass
    return [normalize(text)]


def sections(text: str) -> list[tuple[str, str]]:
    """Split a document into (heading, body) sections at field headers and headings."""
    lines = text.split("\n")
    out, head, buf = [], "", []
    i = 0
    while i < len(lines):
        line = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        is_underlined = line.strip() and UNDERLINE_RE.match(nxt)
        if FIELD_RE.match(line) or MD_HEADING_RE.match(line) or is_underlined:
            if any(b.strip() for b in buf):
                out.append((head, "\n".join(buf)))
            head, buf = line.strip().lstrip("#").strip().rstrip(":"), [line]
            if is_underlined:
                buf.append(nxt)
                i += 1
        else:
            buf.append(line)
        i += 1
    if any(b.strip() for b in buf):
        out.append((head, "\n".join(buf)))
    return out


def units(body: str) -> list[str]:
    """Paragraphs (blank-line separated); lines inside a paragraph are kept as separate units, so a
    Slack channel or a transcript (one message / turn per line) packs message by message."""
    out = []
    for para in re.split(r"\n\s*\n", body):
        lines = [ln for ln in para.split("\n") if ln.strip()]
        if lines:
            out.extend(lines)
            out[-1] += "\n"  # remember the paragraph break for the join below
    return out


def chunk_source(text: str, source_type: str, counter: Counter) -> list[tuple[str, str]]:
    parts = split_emails(text) if source_type == "gmail" else [normalize(text)]
    secs = []
    for part in parts:
        secs.extend(sections(part))

    chunks: list[tuple[str, str]] = []
    cur, cur_tok, cur_head = [], 0, ""

    def flush():
        nonlocal cur, cur_tok
        body = "\n".join(u.rstrip("\n") if j == len(cur) - 1 else u for j, u in enumerate(cur)).strip()
        if body:
            chunks.append((cur_head, body))
        cur, cur_tok = [], 0

    for head, body in secs:
        us = units(body)
        if not us:
            continue
        if cur and cur_tok >= MIN_TOKENS:
            flush()
        if not cur:
            cur_head = head
        for u, n in zip(us, counter.counts(us)):
            if n > MAX_TOKENS:  # one huge unit: fall back to token windows for it alone
                flush()
                cur_head = head
                for w in counter.windows(u, MAX_TOKENS, OVERLAP):
                    chunks.append((head, w.strip()))
                continue
            if cur_tok + n > MAX_TOKENS:
                flush()
                cur_head = head
            cur.append(u)
            cur_tok += n
    flush()
    return chunks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", choices=["fixed", "source"], required=True)
    ap.add_argument("--limit", type=int, default=0, help="chunk only the first N docs (testing)")
    ap.add_argument("--docs", default=str(DOCS))
    ap.add_argument("--tokenizer", default=TOKENIZER, help="HF model id or path to a tokenizer.json")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    out = Path(args.out or f"data/chunks/{args.strategy}.parquet")
    if out.exists():
        raise SystemExit(f"{out} exists. Delete it to rebuild.")
    out.parent.mkdir(parents=True, exist_ok=True)

    counter = Counter(args.tokenizer)
    fixed = args.strategy == "fixed"
    pf = pq.ParquetFile(args.docs)
    total = args.limit or pf.metadata.num_rows
    writer = pq.ParquetWriter(out, SCHEMA, compression="zstd")
    t0, row, n_chunks = time.perf_counter(), 0, 0
    for batch in pf.iter_batches(batch_size=BATCH, columns=["doc_id", "source_type", "title", "content"]):
        recs = {k: [] for k in SCHEMA.names}
        for doc_id, src, title, content in zip(*(batch.column(i).to_pylist() for i in range(4))):
            if row >= total:
                break
            pieces = chunk_fixed(content, counter) if fixed else chunk_source(content, src, counter)
            texts = [t for _, t in pieces]
            for idx, ((head, text), n) in enumerate(zip(pieces, counter.counts(texts) if texts else [])):
                for k, v in (("chunk_id", f"{row}-{idx}"), ("doc_row", row), ("doc_id", doc_id),
                             ("source_type", src), ("title", title or ""), ("section", head),
                             ("chunk_index", idx), ("text", text), ("n_tokens", n)):
                    recs[k].append(v)
            row += 1
        writer.write_table(pa.table(recs, schema=SCHEMA))
        n_chunks += len(recs["chunk_id"])
        el = time.perf_counter() - t0
        print(f"{row:,}/{total:,} docs, {n_chunks:,} chunks, {el:.0f}s", flush=True)
        if row >= total:
            break
    writer.close()
    print(f"done: {row:,} docs -> {n_chunks:,} chunks in {time.perf_counter() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
