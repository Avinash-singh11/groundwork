"""Hybrid search (R3): BM25 keyword search + vector search, merged with Reciprocal Rank Fusion (RRF).

RRF: each document gets sum over the two lists of 1 / (RRF_K + rank), rank starting at 1. A document near the
top of either list ends up near the top. It uses only ranks, not raw scores, so BM25 scores (unbounded) and
cosine similarities (0..1) never need to be put on one scale. RRF_K = 60 is the value from the original RRF paper
(Cormack et al., 2009); it keeps a single #1 rank from outweighing agreement between the two lists.

Both searches run one after the other here; running them in parallel is an R7 (speed) change.

Usage (on the VM):
  python -I backend/groundwork/retrieval/hybrid.py --strategy fixed "how do we roll back perf-canary?"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # backend/, so `groundwork` imports under python -I

if TYPE_CHECKING:  # the database modules load only when a search runs, so rrf() and fuse() import (and test)
    import psycopg  # without the database driver; the R5 agent reuses rrf() to merge its searches

    from groundwork.retrieval import vector

RRF_K = 60
DEPTH = 50  # candidates taken from each list before fusing


def rrf(ranked_lists: list[list[str]], rrf_k: int = RRF_K) -> list[tuple[str, float]]:
    """Fuse ranked lists of doc_ids. Returns (doc_id, rrf score), best first; ties keep first-seen order."""
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, doc_id in enumerate(ranked, 1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (rrf_k + rank)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)


def search(conn: psycopg.Connection, enc: vector.Encoder, question: str, k: int = 10, strategy: str = "fixed",
           depth: int = DEPTH, rrf_k: int = RRF_K, ef_search: int = 0, qvec=None,
           sources: list[str] | None = None) -> list[dict]:
    """sources = only these source types (the agent's per-source MCP tools); None = all, as in R3."""
    from groundwork.retrieval import bm25_pg, vector

    kw =bm25_pg.search(conn, question, k=depth, sources=sources)
    vec = vector.search(conn, enc, question, k=depth, strategy=strategy, ef_search=ef_search, qvec=qvec,
                        sources=sources)
    return fuse(kw, vec, k, rrf_k)


def fuse(kw: list[dict], vec: list[dict], k: int = 10, rrf_k: int = RRF_K) -> list[dict]:
    """RRF-merge the BM25 hits and the vector hits into the top k (split out so the API can trace each step)."""
    info = {h["doc_id"]: h for h in vec}
    info.update({h["doc_id"]: h for h in kw})
    kw_rank = {h["doc_id"]: i for i, h in enumerate(kw, 1)}
    vec_rank = {h["doc_id"]: i for i, h in enumerate(vec, 1)}
    hits = []
    for doc_id, score in rrf([[h["doc_id"] for h in kw], [h["doc_id"] for h in vec]], rrf_k)[:k]:
        h = info[doc_id]
        hits.append({"doc_id": doc_id, "source_type": h["source_type"], "title": h["title"], "score": score,
                     "bm25_rank": kw_rank.get(doc_id), "vector_rank": vec_rank.get(doc_id)})
    return hits


def fetch_docs(conn: psycopg.Connection, doc_ids: list[str]) -> list[dict]:
    """Full text for the given ids, in the given order (uses the docs_doc_id_idx index).
    A reused id (4 in the corpus) returns both of its documents, the same as keyword.fetch_docs for R0."""
    if not doc_ids:
        return []
    rows = conn.execute("SELECT doc_id, source_type, title, content FROM docs WHERE doc_id = ANY(%s) ORDER BY doc_row",
                        (doc_ids,)).fetchall()
    by_id: dict[str, list[dict]] = {}
    for doc_id, src, title, content in rows:
        by_id.setdefault(doc_id, []).append({"doc_id": doc_id, "source_type": src, "title": title, "content": content})
    return [d for i in doc_ids for d in by_id.get(i, [])]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--strategy", choices=["fixed", "source"], default="fixed")
    ap.add_argument("--k", type=int, default=10)
    args = ap.parse_args()
    from groundwork.retrieval import vector

    enc, conn = vector.Encoder(), vector.connect()
    for h in search(conn, enc, args.question, args.k, args.strategy):
        print(f"{h['score']:.4f}  bm25#{h['bm25_rank'] or '-'}  vec#{h['vector_rank'] or '-'}  "
              f"{h['doc_id']}  [{h['source_type']}]  {h['title'][:60]}")


if __name__ == "__main__":
    main()
