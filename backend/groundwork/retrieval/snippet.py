"""Snippets: a short quote from each retrieved document, so the UI can show the evidence, not just a title.

Two steps:
  1. best_chunks: for each document, its fixed chunk (~400 tokens) whose stored vector is closest to the question.
     The vectors are already in Postgres, so this is one small SQL query (exact distance over each doc's own few
     chunks, via the doc_row index), no extra model work. Same query idea as rerank.best_passages.
  2. make_snippet: inside that chunk, the ~300-character window that contains the most question words.
     A chunk is ~1,600 characters, too long for a source card; its start is often not where the answer is.

The snippet is display text only: the answer model still reads the full documents (unchanged R0 prompt).
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # type hints only: the pure functions below then run (and test) without the database driver
    import psycopg

WIDTH = 300  # characters shown per source card
HEAD_CHARS = 2000  # a doc with no chunks (empty content) falls back to its first characters

# Common words that would make every window look relevant.
STOPWORDS = frozenset(
    "a an and are as at be by can could did do does for from had has have how i if in is it its me my of on or our "
    "so than that the their them then there these they this to us was we were what when where which who why will "
    "with would you your about any all also been into just more most not only other over some such".split())

WORD_RE = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*")


def best_chunks(conn: psycopg.Connection, qvec, doc_ids: list[str], strategy: str = "fixed") -> dict[str, str]:
    """doc_id -> its best-matching chunk text. A reused doc_id (4 in the corpus) keeps its first document."""
    if not doc_ids:
        return {}
    rows = conn.execute(
        f"SELECT DISTINCT ON (d.doc_row) d.doc_id, c.text, left(d.content, {HEAD_CHARS}) FROM docs d "
        f"LEFT JOIN chunks_{strategy} c USING (doc_row) WHERE d.doc_id = ANY(%s) "
        f"ORDER BY d.doc_row, c.embedding <=> %s",
        (doc_ids, qvec)).fetchall()
    out: dict[str, str] = {}
    for doc_id, text, head in rows:
        out.setdefault(doc_id, text if text is not None else (head or ""))
    return out


def terms(text: str) -> set[str]:
    """Lowercase words worth matching (no stopwords, no 1-2 letter words)."""
    return {w for w in WORD_RE.findall(text.lower()) if len(w) > 2 and w not in STOPWORDS}


def make_snippet(text: str, question: str, width: int = WIDTH) -> str:
    """The width-character window of text with the most distinct question words, cut at word edges.
    Ties go to the earliest window. "…" marks text cut at either end. Whitespace is collapsed to single spaces."""
    text = " ".join(text.split())
    if len(text) <= width:
        return text
    want = terms(question)
    words = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    best_start, best_score = 0, -1
    for i, (start, _) in enumerate(words):
        if start > len(text) - width // 2:  # a window starting this late would be mostly empty
            break
        window = text[start:start + width]
        score = len(terms(window) & want)
        if score > best_score:
            best_start, best_score = i, score
    start = words[best_start][0]
    end = start + width
    if end < len(text):
        cut = text.rfind(" ", start, end)  # don't cut a word in half
        end = cut if cut > start else end
    body = text[start:end].strip()
    return ("… " if start > 0 else "") + body + (" …" if end < len(text) else "")
