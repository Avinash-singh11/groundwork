"""Reranker (R4): re-score hybrid search's top candidates with a cross-encoder, then re-sort.

A cross-encoder reads the question and one passage together, in one pass of the model, and outputs one relevance
number. BM25 and vector search score the question and the document separately, which is fast but blind to how the
two relate. The cross-encoder is far more accurate, but costs one model pass per candidate, so it only re-orders a
short list (the top `candidates` documents from hybrid RRF search). It can never find a document that hybrid
search missed: the ceiling is hybrid's recall@candidates.

Which text the reranker reads per document: docs average ~4,800 characters (~1,200 tokens) and the model reads 512
tokens. Instead of the first 512 tokens (answers deeper in the doc would be lost), each candidate is represented by
its title + its best-matching fixed chunk (400 tokens): the chunk whose stored vector is closest to the question.
The chunk vectors are already in Postgres, so this is one small SQL query, not extra model work.

Models (ONNX on the CPU, same runtime as the query encoder):
  bge-reranker-v2-m3  568M, 24 layers. BAAI ships no ONNX file: export it once with export_reranker.py.
  bge-reranker-base   278M, 12 layers. BAAI ships onnx/model.onnx in the model repo.
  ms-marco-MiniLM-L6-v2  22M, 6 layers, BERT (not bge): the small, fast candidate for the live link.
  <name>-int8         the same model with int8 weights (quantize_reranker.py), for CPU speed.

Usage (on the VM, POSTGRES_PASSWORD in the environment):
  python -I backend/groundwork/retrieval/rerank.py search "how do we roll back perf-canary?"
  python -I backend/groundwork/retrieval/rerank.py bench --model bge-reranker-base --candidates 50
"""
import argparse
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # backend/, so `groundwork` imports under python -I
from groundwork.retrieval import hybrid, vector

ROOT = Path(__file__).resolve().parents[3]
EXPORT_DIR = ROOT / "data/models"  # git-ignored; export_reranker.py writes here

# revision = the exact model commit, so every run (and the export) uses the same weights.
MODELS = {
    "bge-reranker-v2-m3": {"repo": "BAAI/bge-reranker-v2-m3",
                           "revision": "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e",
                           "local_onnx": EXPORT_DIR / "bge-reranker-v2-m3/model.onnx"},
    "bge-reranker-base": {"repo": "BAAI/bge-reranker-base",
                          "revision": "2cfc18c9415c912f9d8155881c133215df768a70",
                          "repo_onnx": "onnx/model.onnx"},
    # Live-link candidate (approved 2026-11-29): not bge. 6 layers x 384 wide (~11M weights outside the vocabulary
    # table vs ~85M for bge-base), trained on MS MARCO web-search pairs. Apache-2.0. The bge runs stay the R4 result.
    "ms-marco-MiniLM-L6-v2": {"repo": "cross-encoder/ms-marco-MiniLM-L6-v2",
                              "revision": "233902d25c440f23af6f7d6e94d2946bac0bee0a",
                              "repo_onnx": "onnx/model.onnx"},
}
# int8 versions (quantize_reranker.py): same weights stored as 8-bit integers, same tokenizer, for CPU speed.
for _name in list(MODELS):
    MODELS[f"{_name}-int8"] = {"repo": MODELS[_name]["repo"], "revision": MODELS[_name]["revision"],
                               "local_onnx": EXPORT_DIR / f"{_name}-int8/model.onnx", "int8_of": _name}
DEFAULT_MODEL = "bge-reranker-v2-m3"
CANDIDATES = 50   # documents taken from hybrid search and re-scored
MAX_LENGTH = 512  # question + passage tokens per pair (BAAI's recommended max_length for these rerankers)
BATCH = 8         # pairs per model call; padding is per batch, so pairs are sorted by length first


class Reranker:
    def __init__(self, name: str = DEFAULT_MODEL, max_length: int = MAX_LENGTH, batch: int = BATCH) -> None:
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        spec = MODELS[name]
        self.name, self.batch = name, batch
        self.tok = Tokenizer.from_file(hf_hub_download(spec["repo"], "tokenizer.json", revision=spec["revision"]))
        # Pair encoding, from the tokenizer's own template: bge (XLM-R) <s> question </s></s> passage </s>,
        # MiniLM (BERT) [CLS] question [SEP] passage [SEP]. longest_first trims the longer side (the passage).
        self.tok.enable_truncation(max_length, strategy="longest_first")
        pad = "<pad>" if self.tok.token_to_id("<pad>") is not None else "[PAD]"
        self.tok.enable_padding(pad_id=self.tok.token_to_id(pad), pad_token=pad)
        if "local_onnx" in spec:
            path = spec["local_onnx"]
            if not path.exists():
                fix = "quantize_reranker.py" if "int8_of" in spec else "export_reranker.py"
                raise SystemExit(f"{path} missing: run {fix} first")
        else:
            path = hf_hub_download(spec["repo"], spec["repo_onnx"], revision=spec["revision"])
        self.sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.sess.get_inputs()}

    def score(self, question: str, passages: list[str]) -> list[float]:
        """One relevance score per passage (raw logit: higher = more relevant; sigmoid would not change order)."""
        order = sorted(range(len(passages)), key=lambda i: len(passages[i]))
        out = [0.0] * len(passages)
        self.last_lengths = []  # real (unpadded) tokens per pair, for the speed test
        for b in range(0, len(order), self.batch):
            idx = order[b:b + self.batch]
            enc = self.tok.encode_batch([(question, passages[i]) for i in idx])
            self.last_lengths += [sum(e.attention_mask) for e in enc]
            feeds = {"input_ids": np.array([e.ids for e in enc], dtype=np.int64),
                     "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64),
                     # BERT models also take which segment each token is in (0 = question, 1 = passage)
                     "token_type_ids": np.array([e.type_ids for e in enc], dtype=np.int64)}
            logits = self.sess.run(None, {k: v for k, v in feeds.items() if k in self.inputs})[0]
            for i, s in zip(idx, logits[:, 0]):
                out[i] = float(s)
        return out


def best_passages(conn: psycopg.Connection, qvec: np.ndarray, doc_ids: list[str],
                  strategy: str = "fixed") -> list[tuple[str, str]]:
    """(doc_id, title + best chunk) for each document with these ids. A reused doc_id gives one row per document.
    Exact cosine distance over the doc's own chunks (a few per doc, found via the doc_row index), no HNSW involved.
    A doc with no chunks (empty content) falls back to its title + first 2,000 characters."""
    rows = conn.execute(
        f"SELECT DISTINCT ON (d.doc_row) d.doc_id, d.title, c.text, left(d.content, 2000) FROM docs d "
        f"LEFT JOIN chunks_{strategy} c USING (doc_row) WHERE d.doc_id = ANY(%s) "
        f"ORDER BY d.doc_row, c.embedding <=> %s",
        (doc_ids, qvec)).fetchall()
    return [(doc_id, "\n\n".join(p for p in (title, text if text is not None else head) if p))
            for doc_id, title, text, head in rows]


def search(conn: psycopg.Connection, enc: vector.Encoder, rr: Reranker, question: str, k: int = 10,
           candidates: int = CANDIDATES, strategy: str = "fixed", depth: int = hybrid.DEPTH, ef_search: int = 0,
           timings: dict | None = None) -> list[dict]:
    """Hybrid RRF top `candidates` -> cross-encoder scores -> top k. timings (if given) gets ms per stage."""
    t0 = time.perf_counter()
    qvec = enc.encode_query(question)
    cands = hybrid.search(conn, enc, question, k=candidates, strategy=strategy, depth=max(depth, candidates),
                          ef_search=ef_search, qvec=qvec)
    t1 = time.perf_counter()
    passages = best_passages(conn, qvec, [h["doc_id"] for h in cands], strategy)
    t2 = time.perf_counter()
    scores = rr.score(question, [p for _, p in passages])
    t3 = time.perf_counter()
    best: dict[str, float] = {}
    for (doc_id, _), s in zip(passages, scores):
        best[doc_id] = max(s, best.get(doc_id, float("-inf")))  # reused id: keep its better document
    rrf_rank = {h["doc_id"]: i for i, h in enumerate(cands, 1)}
    hits = [{**h, "rrf_rank": rrf_rank[h["doc_id"]], "score": best.get(h["doc_id"], float("-inf"))} for h in cands]
    hits.sort(key=lambda h: h["score"], reverse=True)  # stable: equal scores keep RRF order
    if timings is not None:
        timings.update({"retrieve_ms": (t1 - t0) * 1000, "passages_ms": (t2 - t1) * 1000,
                        "rerank_ms": (t3 - t2) * 1000, "n_pairs": len(passages)})
    return hits[:k]


def bench(conn: psycopg.Connection, enc: vector.Encoder, rr: Reranker, candidates: int, n: int) -> None:
    """Speed test on n benchmark questions that are NOT in the dev slice (so the dev slice stays unseen)."""
    import json

    import pyarrow.parquet as pq

    rows = pq.read_table(ROOT / "data/EnterpriseRAG-Bench/data/questions/test.parquet",
                         columns=["question_id", "question"]).to_pylist()
    dev = set(json.loads((ROOT / "evals/dev_slice_100.json").read_text())["question_ids"])
    qs = [r["question"] for r in sorted(rows, key=lambda r: r["question_id"]) if r["question_id"] not in dev][:n + 1]
    rerank_ms, tokens = [], []
    for i, q in enumerate(qs):
        t: dict = {}
        search(conn, enc, rr, q, candidates=candidates, timings=t)
        if i == 0:
            continue  # first call warms up onnxruntime and the disk cache; not timed
        rerank_ms.append(t["rerank_ms"])
        tokens += rr.last_lengths
        print(f"q{i}: {t['n_pairs']} pairs, retrieve {t['retrieve_ms']:.0f} ms, passages {t['passages_ms']:.0f} ms, "
              f"rerank {t['rerank_ms']:.0f} ms", flush=True)
    print(f"{rr.name}: rerank of {candidates} candidates over {len(rerank_ms)} questions: "
          f"median {statistics.median(rerank_ms):.0f} ms, max {max(rerank_ms):.0f} ms; "
          f"pair length median {statistics.median(tokens):.0f} tokens, {sum(x >= MAX_LENGTH for x in tokens)} of "
          f"{len(tokens)} pairs cut at {MAX_LENGTH}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["search", "bench"])
    ap.add_argument("question", nargs="?", default="")
    ap.add_argument("--model", choices=list(MODELS), default=DEFAULT_MODEL)
    ap.add_argument("--candidates", type=int, default=CANDIDATES)
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--n", type=int, default=10, help="bench: questions to time")
    args = ap.parse_args()
    enc, conn, rr = vector.Encoder(), vector.connect(), Reranker(args.model)
    if args.cmd == "bench":
        bench(conn, enc, rr, args.candidates, args.n)
        return
    if not args.question:
        sys.exit("give a question")
    t: dict = {}
    for h in search(conn, enc, rr, args.question, args.k, args.candidates, timings=t):
        print(f"{h['score']:7.3f}  rrf#{h['rrf_rank']:<3} {h['doc_id']}  [{h['source_type']}]  {h['title'][:60]}")
    print({k: round(v, 1) for k, v in t.items()})


if __name__ == "__main__":
    main()
