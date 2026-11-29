"""Retrieval eval harness: run a retriever over the benchmark questions and score it.

Scores only retrieval (did the right documents come back?), not answers. The answer
generator and judge arrive on Day 2. One run = one folder under results/, never overwritten:
command.txt, config.yaml, prompts/, metrics.json, per_question.jsonl, summary.md.
results/leaderboard.md is regenerated from every metrics.json each time.

Usage:
  python evals/run_retrieval.py --run-id R0-bm25-retrieval --retriever keyword
  python evals/run_retrieval.py --run-id R0-bm25-retrieval --slice full   (all 500, milestones only)
"""
import argparse
import json
import platform
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

QUESTIONS = ROOT / "data/EnterpriseRAG-Bench/data/questions/test.parquet"
DEV_SLICE = ROOT / "evals/dev_slice_100.json"
ALL_KS = (5, 10, 20, 30, 50)  # recall@30/50 show the candidate pool a reranker can re-order (R4)
KS = [k for k in ALL_KS if k <= 20]  # replaced in main() by every value <= --k


def load_questions(slice_name: str) -> list[dict]:
    rows = pq.read_table(
        QUESTIONS, columns=["question_id", "question_type", "question", "expected_doc_ids"]
    ).to_pylist()
    if slice_name == "dev":
        wanted = set(json.loads(DEV_SLICE.read_text())["question_ids"])
        rows = [r for r in rows if r["question_id"] in wanted]
    return sorted(rows, key=lambda r: r["question_id"])


def make_retriever(name: str, db: Path, ef_search: int = 0, depth: int = 50, rerank_model: str = "",
                   candidates: int = 50, stages: dict | None = None):
    """Return search(question, k) -> list of doc_ids, best first. Add new retrievers here (R1+).
    stages (rerank only): filled with per-stage ms after each search."""
    if name == "keyword":
        from groundwork.retrieval.keyword import connect, search

        conn = connect(db)
        return lambda q, k: [h["doc_id"] for h in search(conn, q, k=k)]
    # R1 / R2: pgvector on the VM (latency includes query embedding). "-exact" = no HNSW index (true neighbours).
    if name in ("vector-fixed", "vector-source", "vector-fixed-exact", "vector-source-exact"):
        from groundwork.retrieval.vector import Encoder, connect, search

        enc, conn = Encoder(), connect()
        strategy, exact = name.split("-")[1], name.endswith("-exact")
        return lambda q, k: [h["doc_id"] for h in search(conn, enc, q, k=k, strategy=strategy, exact=exact,
                                                         ef_search=ef_search)]
    # R3 control: BM25 inside Postgres (pg_search) alone, to compare with R0's SQLite BM25 before fusing.
    if name == "bm25-pg":
        from groundwork.retrieval import bm25_pg
        from groundwork.retrieval.vector import connect

        conn = connect()
        return lambda q, k: [h["doc_id"] for h in bm25_pg.search(conn, q, k=k)]
    # R3: BM25 + vector (fixed or source chunks), fused with RRF. depth = candidates from each list.
    if name in ("hybrid-fixed", "hybrid-source"):
        from groundwork.retrieval import hybrid
        from groundwork.retrieval.vector import Encoder, connect

        enc, conn = Encoder(), connect()
        strategy = name.split("-")[1]
        return lambda q, k: [h["doc_id"] for h in hybrid.search(conn, enc, q, k=k, strategy=strategy,
                                                                 depth=max(depth, k), ef_search=ef_search)]
    # R4: hybrid-fixed top `candidates` re-scored by a cross-encoder (title + best chunk per doc).
    if name == "hybrid-fixed-rerank":
        from groundwork.retrieval import rerank
        from groundwork.retrieval.vector import Encoder, connect

        enc, conn, rr = Encoder(), connect(), rerank.Reranker(rerank_model or rerank.DEFAULT_MODEL)
        return lambda q, k: [h["doc_id"] for h in rerank.search(conn, enc, rr, q, k=max(k, candidates),
                                                                candidates=candidates, depth=depth,
                                                                ef_search=ef_search, timings=stages)][:k]
    raise SystemExit(f"unknown retriever: {name}")


WARMUP_QUERIES = 5


def warm_up(search_fn, n: int = WARMUP_QUERIES) -> None:
    """Untimed searches so the index is in the OS disk cache before timing starts (a live server is always warm).
    Uses benchmark questions that are NOT in the dev slice, so the timed questions are never pre-loaded."""
    rows = pq.read_table(QUESTIONS, columns=["question_id", "question"]).to_pylist()
    dev = set(json.loads(DEV_SLICE.read_text())["question_ids"])
    held_out = sorted((r for r in rows if r["question_id"] not in dev), key=lambda r: r["question_id"])
    for r in held_out[:n]:
        search_fn(r["question"])


def percentile(values: list[float], p: float) -> float:
    s = sorted(values)
    pos = (len(s) - 1) * p / 100
    lo, hi = int(pos), min(int(pos) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def score_question(expected: list[str], retrieved: list[str]) -> dict:
    """Recall@k = share of the expected documents found in the top k. None if nothing is expected."""
    out = {}
    exp = set(expected)
    for k in KS:
        out[f"recall@{k}"] = len(exp & set(retrieved[:k])) / len(exp) if exp else None
    ranks = [i + 1 for i, d in enumerate(retrieved) if d in exp]
    out["first_hit_rank"] = ranks[0] if ranks else None
    return out


def mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def aggregate(per_q: list[dict]) -> dict:
    scored = [q for q in per_q if q["expected"]]
    m = {
        "n_questions": len(per_q),
        "n_with_expected_docs": len(scored),
        "n_no_expected_docs": len(per_q) - len(scored),
    }
    for k in KS:
        m[f"recall@{k}"] = mean([q[f"recall@{k}"] for q in scored])
    m["hit@10"] = mean([1.0 if q["first_hit_rank"] and q["first_hit_rank"] <= 10 else 0.0 for q in scored])
    by_type = defaultdict(list)
    for q in scored:
        by_type[q["question_type"]].append(q["recall@10"])
    m["recall@10_by_type"] = {t: round(mean(v), 4) for t, v in sorted(by_type.items())}
    for stage in ("retrieve_ms", "passages_ms", "rerank_ms"):
        vals = [q["stages"][stage] for q in per_q if "stages" in q]
        if vals:
            m[f"{stage}_p50"], m[f"{stage}_p95"] = percentile(vals, 50), percentile(vals, 95)
    lat = [q["latency_ms"] for q in per_q]
    m["latency_ms_p50"] = percentile(lat, 50)
    m["latency_ms_p95"] = percentile(lat, 95)
    return m


def fmt(x, digits=3):
    return "n/a" if x is None else f"{x:.{digits}f}"


def write_summary(path: Path, run_id: str, cfg: dict, m: dict) -> None:
    lines = [
        f"# {run_id}",
        "",
        f"- Retriever: {cfg['retriever']}  |  slice: {cfg['slice']} ({m['n_questions']} questions)",
        f"- Latency measured on: {cfg['hardware']} (retrieval only, no LLM)",
        f"- Questions with no expected docs (excluded from recall): {m['n_no_expected_docs']}",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        *[f"| recall@{k} | {fmt(m[f'recall@{k}'])} |" for k in KS],
        f"| hit@10 (any expected doc in top 10) | {fmt(m['hit@10'])} |",
        f"| search latency p50 (ms) | {fmt(m['latency_ms_p50'], 1)} |",
        f"| search latency p95 (ms) | {fmt(m['latency_ms_p95'], 1)} |",
        *[f"| {s.replace('_ms', '')} stage p50 / p95 (ms) | {fmt(m[s + '_ms_p50'], 1)} / {fmt(m[s + '_ms_p95'], 1)} |"
          for s in ("retrieve", "passages", "rerank") if s + "_ms_p50" in m],
        "",
        "## recall@10 by question type",
        "",
        "| Type | recall@10 |",
        "| --- | --- |",
        *[f"| {t} | {v:.3f} |" for t, v in m["recall@10_by_type"].items()],
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_leaderboard(results_dir: Path) -> None:
    rows = []
    for mf in sorted(results_dir.glob("*/metrics.json")):
        d = json.loads(mf.read_text())
        rows.append((d["run_folder"], d["config"], d["metrics"]))
    lines = [
        "# Leaderboard (regenerated by the eval scripts; do not edit by hand)",
        "",
        "Overall / correctness / completeness / answer doc recall come from the own judge (see each summary.md).",
        "Retrieval recall@10 scores the retriever alone. Latency is per question, where timed.",
        "",
        "| Run folder | Slice | Overall | Correct | Complete | Answer doc recall | Retrieval recall@10 "
        "| p50 ms | p95 ms | Where timed |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for folder, cfg, m in rows:
        lines.append(
            f"| {folder} | {cfg['slice']} | {fmt(m.get('overall'))} | {fmt(m.get('correctness'))} | "
            f"{fmt(m.get('completeness'))} | {fmt(m.get('answer_doc_recall'))} | {fmt(m.get('recall@10'))} | "
            f"{fmt(m['latency_ms_p50'], 1)} | {fmt(m['latency_ms_p95'], 1)} | {cfg['hardware']} |"
        )
    (results_dir / "leaderboard.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    global KS
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True, help="short name, e.g. R0-bm25-retrieval")
    ap.add_argument("--retriever", default="keyword")
    ap.add_argument("--slice", choices=["dev", "full"], default="dev")
    ap.add_argument("--db", default=str(ROOT / "data/index/keyword.sqlite"))
    ap.add_argument("--results-dir", default=str(ROOT / "results"))
    ap.add_argument("--k", type=int, default=20, help="documents kept per question; recall@ every value <= k")
    ap.add_argument("--hardware", default="", help="where latency is measured, e.g. 'Oracle VM A1.Flex 4 OCPU'")
    ap.add_argument("--ef-search", type=int, default=0, help="vector retrievers: HNSW ef_search (0 = smallest safe)")
    ap.add_argument("--depth", type=int, default=50, help="hybrid: candidates from each list before RRF")
    ap.add_argument("--rerank-model", default="", help="rerank: bge-reranker-v2-m3 (default), bge-reranker-base, ms-marco-MiniLM-L6-v2; any + '-int8'")
    ap.add_argument("--candidates", type=int, default=50, help="rerank: hybrid top-N documents to re-score")
    args = ap.parse_args()
    KS = [k for k in ALL_KS if k <= args.k]

    results_dir = Path(args.results_dir)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run_dir = results_dir / f"{args.run_id}__{stamp}"
    if run_dir.exists():
        raise SystemExit(f"{run_dir} exists; results are never overwritten.")

    questions = load_questions(args.slice)
    stages: dict = {}
    search = make_retriever(args.retriever, Path(args.db), args.ef_search, args.depth, args.rerank_model,
                            args.candidates, stages)
    cfg = {
        "retriever": args.retriever,
        "slice": args.slice,
        "k": args.k,
        "db": Path(args.db).name,
        "hardware": args.hardware or f"laptop CPU ({platform.processor() or platform.machine()})",
        "warmup_queries": WARMUP_QUERIES,
    }
    if args.retriever.startswith("vector-"):
        cfg["ef_search"] = min(1000, max(args.k * 5, args.ef_search or 100))  # the value search() actually sets
    if args.retriever.startswith("hybrid-"):
        from groundwork.retrieval.hybrid import RRF_K

        depth = max(args.depth, args.k, args.candidates if args.retriever.endswith("-rerank") else 0)
        cfg.update({"fusion": "rrf", "rrf_k": RRF_K, "depth_per_list": depth,
                    "ef_search": min(1000, max(depth * 5, args.ef_search or 100))})
    if args.retriever.endswith("-rerank"):
        from groundwork.retrieval import rerank

        name = args.rerank_model or rerank.DEFAULT_MODEL
        cfg.update({"rerank_model": f"{rerank.MODELS[name]['repo']}@{rerank.MODELS[name]['revision'][:8]}",
                    "rerank_precision": "int8 (dynamic quantization)" if name.endswith("-int8") else "fp32",
                    "rerank_runtime": "onnxruntime CPU", "candidates": args.candidates,
                    "rerank_text": "title + best fixed chunk (closest stored vector)",
                    "rerank_max_length": rerank.MAX_LENGTH, "rerank_batch": rerank.BATCH})
    if not args.retriever.startswith(("keyword",)):
        cfg["db"] = "postgres (Oracle VM)"

    warm_up(lambda q: search(q, args.k))
    per_q = []
    for i, q in enumerate(questions, 1):
        t0 = time.perf_counter()
        retrieved = search(q["question"], args.k)
        latency = (time.perf_counter() - t0) * 1000
        rec = {
            "question_id": q["question_id"],
            "question_type": q["question_type"],
            "expected": q["expected_doc_ids"],
            "retrieved": retrieved,
            "latency_ms": round(latency, 2),
            **score_question(q["expected_doc_ids"], retrieved),
        }
        if stages:
            rec["stages"] = {k: round(v, 2) for k, v in stages.items()}
        per_q.append(rec)
        if i % 25 == 0 or i == len(questions):
            print(f"{i}/{len(questions)} questions", flush=True)

    metrics = aggregate(per_q)

    run_dir.mkdir(parents=True)
    (run_dir / "prompts").mkdir()
    (run_dir / "prompts" / "none.txt").write_text("Retrieval-only run: no LLM prompts.\n")
    (run_dir / "command.txt").write_text(" ".join([Path(sys.executable).name, *sys.argv]) + "\n")
    (run_dir / "config.yaml").write_text("".join(f"{k}: {json.dumps(v)}\n" for k, v in cfg.items()))
    (run_dir / "metrics.json").write_text(
        json.dumps({"run_folder": run_dir.name, "config": cfg, "metrics": metrics}, indent=2)
    )
    with (run_dir / "per_question.jsonl").open("w", encoding="utf-8") as f:
        for rec in per_q:
            f.write(json.dumps(rec) + "\n")
    write_summary(run_dir / "summary.md", args.run_id, cfg, metrics)
    write_leaderboard(results_dir)

    print(f"saved {run_dir}")
    print(f"recall@10={fmt(metrics['recall@10'])}  hit@10={fmt(metrics['hit@10'])}  "
          f"p50={fmt(metrics['latency_ms_p50'], 1)}ms  p95={fmt(metrics['latency_ms_p95'], 1)}ms")


if __name__ == "__main__":
    main()
