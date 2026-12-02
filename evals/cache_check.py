"""Semantic cache checks (R7): is the threshold safe, does it catch rewordings, and how fast is a hit?

  threshold  embeds the 100 dev questions and the golden questions with the same bge-small query encoder the API
             uses. (1) Highest similarity between two DIFFERENT questions: any threshold at or below it would answer
             one question with another's answer (a false hit). (2) The generator model rewrites 30 dev questions
             in other words (same meaning); the share of rewordings at or above each threshold is the hit rate a
             user asking the same thing differently would get.
  replay     asks N dev questions through the API's fast pipeline after the R7 run (which stored them in the
             cache) and times them: the latency of a cache hit, next to the same questions' R7 latency.

Results go to results/cache-check__<time>/ (cache_check.json + summary.md; no metrics.json, so the answer
leaderboard ignores it).

Usage (VM, in a container on the compose network):
  python -I evals/cache_check.py threshold
  python -I evals/cache_check.py replay --api http://backend:8000 --r7 results/R7-fast__<time> --n 20
"""
import argparse
import json
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_answers import ask_api, load_questions  # noqa: E402
from run_retrieval import percentile  # noqa: E402

THRESHOLDS = (0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98)
N_PARAPHRASES = 30
SEED = 11

PARAPHRASE_PROMPT = """Rewrite this question so it asks for exactly the same information in different words, the \
way another employee might type it. Keep every name, number and specific detail; change the wording and order. \
Return only the rewritten question.

Question: {question}"""


def out_dir(kind: str) -> Path:
    d = ROOT / "results" / f"cache-check-{kind}__{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    d.mkdir(parents=True)
    return d


def threshold(args) -> None:
    from groundwork.cache.semantic import THRESHOLD
    from groundwork.llm.gateway import complete, resolve
    from groundwork.retrieval.vector import Encoder

    enc = Encoder()
    dev = load_questions("dev", 0)
    try:
        golden = load_questions("golden", 0)
    except (SystemExit, FileNotFoundError):  # no frozen golden set yet: dev only
        golden = []
    qs = [q["question"] for q in dev + golden]
    vecs = np.stack([enc.encode_query(q) for q in qs])
    sims = vecs @ vecs.T
    np.fill_diagonal(sims, -1)
    i, j = np.unravel_index(int(np.argmax(sims)), sims.shape)
    top_pairs = sorted(((float(sims[a, b]), qs[a], qs[b]) for a in range(len(qs)) for b in range(a + 1, len(qs))),
                       reverse=True)[:5]

    rng = random.Random(SEED)
    picked = rng.sample(dev, N_PARAPHRASES)
    para = []
    for q in picked:
        res = complete("generator", [{"role": "user", "content": PARAPHRASE_PROMPT.format(question=q["question"])}],
                       **({"reasoning_effort": "none"} if "qwen" in resolve("generator") else {}))
        p = res.text.strip().strip('"')
        para.append({"question_id": q["question_id"], "question": q["question"], "paraphrase": p,
                     "similarity": float(enc.encode_query(q["question"]) @ enc.encode_query(p))})
        print(f"{q['question_id']} {para[-1]['similarity']:.4f}", flush=True)
    psims = [p["similarity"] for p in para]
    table = [{"threshold": t,
              "false_hit_pairs": int(((sims >= t).sum()) // 2),
              "paraphrase_hit_rate": round(sum(s >= t for s in psims) / len(psims), 3)} for t in THRESHOLDS]
    result = {"questions": len(qs), "dev": len(dev), "golden": len(golden), "encoder": "bge-small-en-v1.5",
              "max_distinct_similarity": float(sims[i, j]), "closest_pair": [qs[i], qs[j]],
              "top_distinct_pairs": [{"similarity": s, "a": a, "b": b} for s, a, b in top_pairs],
              "paraphrases": para, "paraphrase_similarity_min": min(psims),
              "paraphrase_similarity_median": float(np.median(psims)), "generator": resolve("generator"),
              "thresholds": table, "threshold_in_code": THRESHOLD}
    d = out_dir("threshold")
    (d / "cache_check.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [f"# Semantic cache threshold check ({len(qs)} distinct questions, {len(para)} rewordings)", "",
             f"- Encoder: bge-small-en-v1.5 (the API's query encoder). Rewordings by {resolve('generator')}.",
             f"- Highest similarity between two different questions: {sims[i, j]:.4f}",
             f"- Rewordings: median similarity {np.median(psims):.4f}, lowest {min(psims):.4f}",
             f"- Threshold in code (groundwork/cache/semantic.py): {THRESHOLD}", "",
             "| Threshold | Different-question pairs that would hit (false hits) | Rewordings that hit |",
             "| --- | --- | --- |",
             *[f"| {r['threshold']:.2f} | {r['false_hit_pairs']} | {r['paraphrase_hit_rate']:.3f} |" for r in table], ""]
    (d / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"saved {d}")


def replay(args) -> None:
    r7 = [json.loads(l) for l in (Path(args.r7) / "per_question.jsonl").open(encoding="utf-8")]
    dev = {q["question_id"]: q for q in load_questions("dev", 0)}
    picked = random.Random(SEED).sample(r7, args.n)
    rows = []
    for r in picked:
        t0 = time.perf_counter()
        res = ask_api(args.api, dev[r["question_id"]]["question"], "fast")
        hit = res["done"].get("cache", {}).get("hit", False)
        rows.append({"question_id": r["question_id"], "hit": hit, "latency_ms": res["latency_ms"],
                     "ttft_ms": res["ttft_ms"], "r7_latency_ms": r["latency_ms"], "r7_path": r["route"]["path"],
                     "same_answer": res["answer"].strip() == r["answer"].strip()})
        print(f"{r['question_id']} hit={hit} {res['latency_ms']} ms (R7 {r['latency_ms']} ms)", flush=True)
        time.sleep(max(0.0, 0.2 - (time.perf_counter() - t0)))
    hits = [x for x in rows if x["hit"]]
    lat, base = [x["latency_ms"] for x in hits], [x["r7_latency_ms"] for x in hits]
    result = {"api": args.api, "r7_run": Path(args.r7).name, "asked": len(rows), "hits": len(hits),
              "same_answer": sum(x["same_answer"] for x in hits),
              "hit_latency_ms_p50": percentile(lat, 50) if lat else None,
              "hit_latency_ms_p95": percentile(lat, 95) if lat else None,
              "same_questions_r7_latency_ms_p50": percentile(base, 50) if base else None,
              "same_questions_r7_latency_ms_p95": percentile(base, 95) if base else None, "rows": rows}
    if lat:
        result["latency_cut_p50"] = round(1 - result["hit_latency_ms_p50"] / result["same_questions_r7_latency_ms_p50"], 4)
    d = out_dir("replay")
    (d / "cache_check.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    lines = [f"# Semantic cache replay ({len(rows)} dev questions asked again after {Path(args.r7).name})", "",
             f"- Measured by the harness calling {args.api} (Oracle VM A1.Flex 4 OCPU, ARM), same machine as R7.",
             f"- Hits: {len(hits)}/{len(rows)}; identical answer text: {result['same_answer']}/{len(hits)}", "",
             "| | p50 ms | p95 ms |", "| --- | --- | --- |",
             f"| Cache hit (this check) | {result['hit_latency_ms_p50']} | {result['hit_latency_ms_p95']} |",
             f"| Same questions in the R7 run | {result['same_questions_r7_latency_ms_p50']} | "
             f"{result['same_questions_r7_latency_ms_p95']} |", ""]
    if lat:
        lines.append(f"- p50 latency cut on a hit: {result['latency_cut_p50']:.1%}")
    (d / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"saved {d}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("threshold")
    rp = sub.add_parser("replay")
    rp.add_argument("--api", required=True)
    rp.add_argument("--r7", required=True, help="the R7 run folder whose questions are in the cache")
    rp.add_argument("--n", type=int, default=20)
    args = ap.parse_args()
    {"threshold": threshold, "replay": replay}[args.cmd](args)


if __name__ == "__main__":
    main()
