"""Results page data (Day 12): every finished run in results/ -> frontend/lib/results.json.

The page (frontend/app/results/page.tsx) is built from this file, so every number it shows comes from a run's
metrics.json (or a cache check's cache_check.json). Run on the laptop after new run folders are copied in:
  python -I evals/export_results.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "frontend/lib/results.json"  # not frontend/data/: .gitignore ignores every data/ folder

# The ladder: which run folder stands for each rung (the official run named in docs/decisions.md and CLAUDE.md).
# Folders not listed still appear in "all runs".
RUNGS = [
    ("R0", "Keyword search (BM25) baseline", "R0-bm25__20261123-074058", "R0-bm25-retrieval__20261122-015512"),
    ("R1", "Vector search only", None, "R1-vector-fixed-efc200-retrieval__20261125-070817"),
    ("R2", "Source-aware chunking", None, "R2-vector-source-retrieval__20261128-062653"),
    ("R3", "Hybrid search + RRF fusion", "R3-hybrid-fixed__20261201-105300", "R3-hybrid-fixed-retrieval__20261125-093617"),
    ("R4", "Reranker (bge-reranker-v2-m3)", None,
     "R4-rerank-bge-reranker-v2-m3-int8-c50-retrieval__20261129-082233"),
    ("R5", "LangGraph agent + MCP tools", "R5-agent__20261201-150851", None),
    ("R6", "Guardrails: quote check, verifier, refuse", "R6-guardrails__20261202-080143", None),
    ("R7", "Cache + router + parallel search", "R7-fast__", None),  # prefix: the newest finished R7-fast run
]
SERVED = "R3"  # the live pipeline (PIPELINE=hybrid); change only with a decision row


def load(folder: str) -> dict | None:
    f = RESULTS / folder / "metrics.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    return d


def newest(prefix: str) -> str | None:
    done = sorted(p.name for p in RESULTS.glob(f"{prefix}*") if (p / "metrics.json").exists())
    return done[-1] if done else None


def answer_row(folder: str) -> dict:
    d = load(folder)
    m, c = d["metrics"], d["config"]
    return {"folder": folder, "slice": c["slice"], "n": m["n_questions"], "answerer": c.get("answerer"),
            "pipeline": c.get("pipeline") or "local", "overall": m["overall"], "correctness": m["correctness"],
            "completeness": m["completeness"], "p50_ms": m["latency_ms_p50"], "p95_ms": m["latency_ms_p95"],
            "ttft_p50_ms": m.get("ttft_ms_p50"), "cost_per_question": m.get("answer_cost_usd_per_question"),
            "llm_calls": m.get("llm_calls_per_question"), "hardware": c.get("hardware"), "judge": c.get("judge"),
            "by_type": m.get("overall_by_type", {}), "fast": m.get("fast"), "fallbacks": m.get("answer_fallbacks")}


def retrieval_row(folder: str) -> dict:
    d = load(folder)
    m, c = d["metrics"], d["config"]
    return {"folder": folder, "recall_at_10": m.get("recall@10"), "p50_ms": m["latency_ms_p50"],
            "p95_ms": m["latency_ms_p95"], "hardware": c.get("hardware")}


def main() -> None:
    ladder = []
    for rung, change, answers, retrieval in RUNGS:
        a = newest(answers) if answers and answers.endswith("__") else answers
        row = {"rung": rung, "change": change, "served": rung == SERVED,
               "answers": answer_row(a) if a and load(a) else None,
               "retrieval": retrieval_row(retrieval) if retrieval and load(retrieval) else None}
        if row["answers"] or row["retrieval"]:
            ladder.append(row)
    models = []
    r3 = next((r["answers"] for r in ladder if r["rung"] == "R3"), None)
    if r3:
        models.append({**r3, "label": r3["answerer"]})
    for p in sorted(RESULTS.glob("R8-*")):
        if load(p.name) and load(p.name)["config"]["slice"] == "dev":
            row = answer_row(p.name)
            models.append({**row, "label": row["answerer"]})
    golden = [answer_row(p.name) for p in sorted(RESULTS.glob("*-golden__*")) if load(p.name)]
    full = [answer_row(p.name) for p in sorted(RESULTS.glob("*-full500__*"))
            if load(p.name) and load(p.name)["config"]["slice"] == "full"]
    cache = {}
    for kind in ("threshold", "replay"):
        found = sorted(p for p in RESULTS.glob(f"cache-check-{kind}__*") if (p / "cache_check.json").exists())
        if found:
            data = json.loads((found[-1] / "cache_check.json").read_text(encoding="utf-8"))
            data.pop("paraphrases", None)
            data.pop("rows", None)
            data.pop("top_distinct_pairs", None)
            cache[kind] = {"folder": found[-1].name, **data}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"served": SERVED, "ladder": ladder, "models": models, "golden": golden,
                               "full": full, "cache": cache}, indent=1), encoding="utf-8")
    print(f"wrote {OUT}: {len(ladder)} rungs, {len(models)} models, {len(golden)} golden runs, {len(full)} full runs, cache {list(cache)}")


if __name__ == "__main__":
    main()
