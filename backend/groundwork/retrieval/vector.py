"""Vector search over chunk embeddings in Postgres + pgvector (R1 = fixed chunks, R2 = source-aware chunks).

Query vectors use the same model as the chunk vectors (BAAI/bge-small-en-v1.5), from BAAI's official full-precision
ONNX file, run with onnxruntime on the CPU. Same weights as the Kaggle GPU job, but without PyTorch (a ~15 MB runtime
instead of several hundred MB). Pooling = the [CLS] token, then normalise to length 1, exactly as the model's
sentence-transformers config does (1_Pooling: cls, 2_Normalize).

Usage (on the VM, POSTGRES_PASSWORD in the environment). -I is required: without it Python puts this folder first
on the import path and our keyword.py hides the standard library's `keyword` module.
  python -I backend/groundwork/retrieval/vector.py check --strategy fixed      # stored vs re-computed vectors
  python -I backend/groundwork/retrieval/vector.py search --strategy fixed "how do we roll back perf-canary?"
"""
import argparse
import os
import sys

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

MODEL_REPO = "BAAI/bge-small-en-v1.5"
# bge's recommended instruction for short retrieval queries. Passages (chunks) are embedded without it.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
# Filtered (per-source) searches: most chunks the iterative HNSW scan may look at. pgvector's default is 20,000;
# kept explicit so the trace and the docs say what the agent's tools used.
MAX_SCAN_TUPLES = 20_000


class Encoder:
    def __init__(self) -> None:
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        self.tok = Tokenizer.from_file(hf_hub_download(MODEL_REPO, "tokenizer.json"))
        self.tok.enable_truncation(512)
        self.tok.no_padding()
        self.sess = ort.InferenceSession(hf_hub_download(MODEL_REPO, "onnx/model.onnx"),
                                         providers=["CPUExecutionProvider"])

    def encode(self, text: str) -> np.ndarray:
        e = self.tok.encode(text)  # adds [CLS] ... [SEP]
        feeds = {name: np.array([ids], dtype=np.int64)
                 for name, ids in (("input_ids", e.ids), ("attention_mask", e.attention_mask),
                                   ("token_type_ids", e.type_ids))}
        cls = self.sess.run(None, feeds)[0][0, 0]  # last_hidden_state[batch 0, token 0] = [CLS]
        return (cls / np.linalg.norm(cls)).astype(np.float32)

    def encode_query(self, question: str) -> np.ndarray:
        return self.encode(QUERY_PREFIX + question)


def connect() -> psycopg.Connection:
    pw = os.environ.get("POSTGRES_PASSWORD")
    if not pw:
        raise SystemExit("POSTGRES_PASSWORD is not set (pass --env-file infra/.env to docker run).")
    conn = psycopg.connect(host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
                           port=int(os.environ.get("POSTGRES_PORT", "5432")),
                           user=os.environ.get("POSTGRES_USER", "groundwork"),
                           dbname=os.environ.get("POSTGRES_DB", "groundwork"), password=pw, autocommit=True)
    register_vector(conn)
    return conn


def search(conn: psycopg.Connection, enc: Encoder, question: str, k: int = 10, strategy: str = "fixed",
           chunks_per_doc: int = 5, exact: bool = False, ef_search: int = 0,
           qvec: np.ndarray | None = None, sources: list[str] | None = None) -> list[dict]:
    """Top-k unique documents. Fetches k * chunks_per_doc nearest chunks (one doc often has several close
    chunks), then keeps each doc's best chunk. Distance = cosine distance (0 = same direction).
    exact=True turns the HNSW index off, so Postgres compares against every chunk: slow, but the true nearest
    neighbours. Used once to measure how much recall the approximate index loses.
    qvec = an already computed query vector (the reranker reuses it), so the question is embedded only once."""
    n = k * chunks_per_doc
    vec = qvec if qvec is not None else enc.encode_query(question)
    conn.execute(f"SET enable_indexscan = {'off' if exact else 'on'}")
    # ef_search = how many candidates HNSW keeps while walking the graph. More = closer to exact search, but slower.
    # It also caps the rows returned, so it must be >= n. pgvector allows up to 1000. 0 = the smallest safe value.
    conn.execute(f"SET hnsw.ef_search = {min(1000, max(n, ef_search or 100))}")
    # sources (Day 8, the agent's MCP tools): a filtered search. A plain HNSW scan returns at most ef_search chunks
    # and the filter runs after it, so a rare source (confluence = 1% of docs) could come back nearly empty.
    # pgvector 0.8's iterative scan keeps walking the graph until LIMIT rows pass the filter (or max_scan_tuples
    # chunks were looked at). relaxed_order = results may be slightly out of order, so we sort again outside.
    # Set on every call: the API's pooled connections must not keep the setting for unfiltered searches.
    conn.execute(f"SET hnsw.iterative_scan = {'relaxed_order' if sources else 'off'}")
    if sources:
        conn.execute(f"SET hnsw.max_scan_tuples = {MAX_SCAN_TUPLES}")
        rows = conn.execute(
            f"WITH c AS MATERIALIZED ("
            f"  SELECT d.doc_id, d.source_type, d.title, c.chunk_id, c.embedding <=> %s AS dist"
            f"  FROM chunks_{strategy} c JOIN docs d USING (doc_row)"
            f"  WHERE d.source_type IN ({', '.join(['%s'] * len(sources))})"
            f"  ORDER BY c.embedding <=> %s LIMIT %s"
            f") SELECT * FROM c ORDER BY dist",
            (vec, *sources, vec, n)).fetchall()
    else:
        rows = conn.execute(
            f"SELECT d.doc_id, d.source_type, d.title, c.chunk_id, c.dist FROM ("
            f"  SELECT doc_row, chunk_id, embedding <=> %s AS dist FROM chunks_{strategy}"
            f"  ORDER BY embedding <=> %s LIMIT %s"
            f") c JOIN docs d USING (doc_row) ORDER BY c.dist",
            (vec, vec, n)).fetchall()
    hits, seen = [], set()
    for doc_id, src, title, chunk_id, dist in rows:
        if doc_id not in seen:
            seen.add(doc_id)
            hits.append({"doc_id": doc_id, "source_type": src, "title": title, "chunk_id": chunk_id,
                         "score": 1 - dist})
            if len(hits) == k:
                break
    return hits


def check(conn: psycopg.Connection, enc: Encoder, strategy: str, n: int = 20) -> None:
    """Re-embed n stored chunks here on the CPU and compare with the vectors the Kaggle GPU job stored.
    Same model + same input text should give cosine similarity ~1.0 (fp16 on GPU vs fp32 here: tiny gap)."""
    rows = conn.execute(
        f"SELECT d.title, c.section, c.text, c.embedding FROM chunks_{strategy} c "
        f"JOIN docs d USING (doc_row) ORDER BY random() LIMIT %s", (n,)).fetchall()
    sims = []
    for title, section, text, stored in rows:
        parts = [title] if title else []
        if strategy == "source" and section and not text.startswith(section):
            parts.append(section)
        parts.append(text)
        sims.append(float(np.dot(enc.encode("\n\n".join(parts)), stored.to_numpy())))  # pgvector returns a Vector
    print(f"{strategy}: cosine(stored, recomputed) over {len(sims)} chunks: "
          f"min {min(sims):.4f}, mean {sum(sims) / len(sims):.4f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "search"])
    ap.add_argument("question", nargs="?", default="")
    ap.add_argument("--strategy", choices=["fixed", "source"], default="fixed")
    ap.add_argument("--k", type=int, default=10)
    args = ap.parse_args()
    enc, conn = Encoder(), connect()
    if args.cmd == "check":
        check(conn, enc, args.strategy)
    else:
        if not args.question:
            sys.exit("give a question")
        for h in search(conn, enc, args.question, args.k, args.strategy):
            print(f"{h['score']:.3f}  {h['doc_id']}  [{h['source_type']}]  {h['title'][:70]}")


if __name__ == "__main__":
    main()
