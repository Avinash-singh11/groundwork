"""Keyword (BM25) search inside Postgres, with ParadeDB pg_search: the keyword half of hybrid search (R3).

Same idea as R0's SQLite FTS5 search (keyword.py): the index covers title + content with English stemming, and the
query is the question's informative words OR-ed together (same stop list as R0). `|||` = "match any of these words";
pg_search tokenizes the query with the column's own tokenizer, so query words are stemmed like the index.

Usage (on the VM, POSTGRES_PASSWORD in the environment; -I for the same reason as vector.py):
  python -I backend/groundwork/retrieval/bm25_pg.py "how do we roll back perf-canary?"
"""
import argparse
import re
import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # backend/, so `groundwork` imports under python -I
from groundwork.retrieval.keyword import STOPWORDS  # same stop list as R0, so the query side matches


def build_query(text: str) -> str:
    """Informative words of the question, space-separated (`|||` ORs them). Same tokens as R0's FTS5 query."""
    seen, tokens = set(), []
    for tok in re.findall(r"[a-z0-9]+", text.lower()):
        if len(tok) > 1 and tok not in STOPWORDS and tok not in seen:
            seen.add(tok)
            tokens.append(tok)
    return " ".join(tokens)


def search(conn: psycopg.Connection, question: str, k: int = 10, sources: list[str] | None = None) -> list[dict]:
    """Top-k unique documents by BM25 score (title and content both count, as in R0).
    Fetches 2k rows because 4 doc_ids are reused by 2 docs each; keeps each id's best row.
    sources (Day 8, the agent's MCP tools): only these source types. `source_type IN (...)` is pushed down into the
    BM25 index scan because the index holds source_type as a literal field (load_pg.py bm25 --rebuild); ParadeDB
    documents IN, not = ANY, as the pushdown form for text. Without that field the filter would run row by row."""
    q = build_query(question)
    if not q:
        return []
    where, params = "(title ||| %s::text OR content ||| %s::text)", [q, q]
    if sources:
        where += f" AND source_type IN ({', '.join(['%s'] * len(sources))})"
        params += list(sources)
    rows = conn.execute(
        f"SELECT doc_id, source_type, title, pdb.score(doc_row) AS score FROM docs WHERE {where} "
        "ORDER BY pdb.score(doc_row) DESC LIMIT %s",
        (*params, 2 * k)).fetchall()
    hits, seen = [], set()
    for doc_id, src, title, score in rows:
        if doc_id not in seen:
            seen.add(doc_id)
            hits.append({"doc_id": doc_id, "source_type": src, "title": title, "score": float(score)})
            if len(hits) == k:
                break
    return hits


def main() -> None:
    from groundwork.retrieval.vector import connect

    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--k", type=int, default=10)
    args = ap.parse_args()
    conn = connect()
    print(f"query: {build_query(args.question)}")
    for h in search(conn, args.question, args.k):
        print(f"{h['score']:.3f}  {h['doc_id']}  [{h['source_type']}]  {h['title'][:70]}")


if __name__ == "__main__":
    main()
