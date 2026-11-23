"""Keyword (BM25) search over the SQLite FTS5 index."""
import re
import sqlite3
from pathlib import Path

DEFAULT_DB = Path("data/index/keyword.sqlite")

# Small English stop list so OR-queries are driven by the informative words.
STOPWORDS = frozenset(
    "a an and are as at be been but by can did do does for from had has have how i if in into is it its "
    "of on or our s so than that the their then there these this to us was we were what when where which "
    "who whom why will with would you your".split()
)


def connect(db_path: Path = DEFAULT_DB) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)


def build_match_query(text: str) -> str:
    """Turn a natural-language question into a safe FTS5 OR query."""
    seen, tokens = set(), []
    for tok in re.findall(r"[a-z0-9]+", text.lower()):
        if len(tok) > 1 and tok not in STOPWORDS and tok not in seen:
            seen.add(tok)
            tokens.append(f'"{tok}"')
    return " OR ".join(tokens)


def fetch_docs(conn: sqlite3.Connection, doc_ids: list[str]) -> list[dict]:
    """Full text for the given ids, in the given order. A reused id returns both of its documents."""
    if not doc_ids:
        return []
    rows = conn.execute(
        f"SELECT doc_id, source_type, title, content FROM docs WHERE doc_id IN ({','.join('?' * len(doc_ids))})",
        doc_ids,
    ).fetchall()
    by_id: dict[str, list[dict]] = {}
    for r in rows:
        by_id.setdefault(r[0], []).append({"doc_id": r[0], "source_type": r[1], "title": r[2], "content": r[3]})
    return [d for i in doc_ids for d in by_id.get(i, [])]


def search(conn: sqlite3.Connection, question: str, k: int = 10, source_types: list[str] | None = None) -> list[dict]:
    match = build_match_query(question)
    if not match:
        return []
    # A few doc_ids appear twice in the dataset (two different docs). Fetch 2k rows (no id
    # repeats more than twice) and keep each id's best-ranked row, so callers get k unique ids.
    if source_types:
        # Filtering needs the docs table before the LIMIT, so join first (slower on broad queries).
        sql = (
            "SELECT d.doc_id, d.source_type, d.title, bm25(docs_fts) AS score "
            "FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid "
            f"WHERE docs_fts MATCH ? AND d.source_type IN ({','.join('?' * len(source_types))}) "
            "ORDER BY score LIMIT ?"
        )
        params: list = [match, *source_types, 2 * k]
    else:
        # Rank inside the FTS index first, then look up only the top rows. Question OR-queries
        # match ~90% of the corpus; joining every match before sorting took ~45 s per query.
        sql = (
            "SELECT d.doc_id, d.source_type, d.title, f.score FROM ("
            "SELECT rowid, bm25(docs_fts) AS score FROM docs_fts WHERE docs_fts MATCH ? "
            "ORDER BY score LIMIT ?) f JOIN docs d ON d.rowid = f.rowid ORDER BY f.score"
        )
        params = [match, 2 * k]
    hits, seen = [], set()
    for r in conn.execute(sql, params):
        if r[0] not in seen:
            seen.add(r[0])
            hits.append({"doc_id": r[0], "source_type": r[1], "title": r[2], "score": r[3]})
            if len(hits) == k:
                break
    return hits
