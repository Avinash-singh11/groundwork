"""Answer eval: retrieve -> answer -> judge, over the benchmark questions, scored like the leaderboard.

Overall = mean(correct x completeness), the benchmark's primary metric. Also correctness,
completeness, answer document recall, extra documents, latency p50/p95 and cost per question.

Saves progress after every question, so a run stopped by a daily rate limit resumes with
--resume <run folder>. A run folder is finished when metrics.json exists.

Usage:
  python evals/run_answers.py --run-id R0-bm25                       (100-question dev slice)
  python evals/run_answers.py --run-id probe --limit 5 --results-dir <somewhere else>
  python evals/run_answers.py --resume results/R0-bm25__20261122-090000
"""
import argparse
import json
import platform
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import litellm
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_retrieval import QUESTIONS, ROOT, DEV_SLICE, WARMUP_QUERIES, fmt, mean, percentile, warm_up, write_leaderboard  # noqa: E402

from groundwork.llm import answer as answer_mod  # noqa: E402
from groundwork.llm.answer import answer, strip_citations  # noqa: E402
from groundwork.llm.gateway import resolve  # noqa: E402
from groundwork.retrieval.keyword import connect, fetch_docs, search  # noqa: E402
import judge as judge_mod  # noqa: E402
from judge import judge_completeness, judge_correctness  # noqa: E402


def load_questions(slice_name: str, limit: int) -> list[dict]:
    rows = pq.read_table(
        QUESTIONS,
        columns=["question_id", "question_type", "question", "expected_doc_ids", "gold_answer", "answer_facts"],
    ).to_pylist()
    if slice_name == "dev":
        wanted = set(json.loads(DEV_SLICE.read_text())["question_ids"])
        rows = [r for r in rows if r["question_id"] in wanted]
    rows.sort(key=lambda r: r["question_id"])
    return rows[:limit] if limit else rows


def run_one(conn, q: dict, k: int) -> dict:
    t0 = time.perf_counter()
    retrieved = [h["doc_id"] for h in search(conn, q["question"], k=k)]
    docs = fetch_docs(conn, retrieved)
    t1 = time.perf_counter()
    ans = answer(q["question"], docs)
    t2 = time.perf_counter()

    clean = strip_citations(ans["answer"])
    corr = judge_correctness(q["question"], q["gold_answer"], clean)
    comp = judge_completeness(clean, q["answer_facts"])

    expected, cited = set(q["expected_doc_ids"]), ans["document_ids"]
    llm = ans["llm"]
    judge_usage: dict = {}
    for part in (corr["usage"], comp["usage"]):
        for key, val in part.items():
            judge_usage[key] = judge_usage.get(key, 0) + val
    return {
        "question_id": q["question_id"],
        "question_type": q["question_type"],
        "answer": ans["answer"],
        "document_ids": cited,
        "retrieved": retrieved,
        "expected": q["expected_doc_ids"],
        "correct": corr["correct"],
        "judge_reason": corr["reason"],
        "completeness": comp["completeness"],
        "facts_ok": comp["facts_ok"],
        "score": (1.0 if corr["correct"] else 0.0) * comp["completeness"] / 100,
        "answer_doc_recall": len(expected & set(cited)) / len(expected) if expected else None,
        "extra_docs": len(set(cited) - expected) if expected else None,
        "retrieval_ms": round((t1 - t0) * 1000, 1),
        "answer_ms": round((t2 - t1) * 1000, 1),
        "latency_ms": round((t2 - t0) * 1000, 1),  # what a user waits: retrieval + answer (judge excluded)
        "answer_tokens_in": llm.input_tokens,
        "answer_tokens_out": llm.output_tokens,
        "answer_cost_usd": llm.cost_usd,
        "answer_retries": llm.retries,
        "judge_usage": judge_usage,
    }


def aggregate(per_q: list[dict]) -> dict:
    with_docs = [r for r in per_q if r["expected"]]
    by_type = defaultdict(list)
    for r in per_q:
        by_type[r["question_type"]].append(r["score"])
    costs = [r["answer_cost_usd"] for r in per_q]
    judge_tokens = [r["judge_usage"].get("input_tokens", 0) + r["judge_usage"].get("output_tokens", 0) for r in per_q]
    return {
        "n_questions": len(per_q),
        "overall": mean([r["score"] for r in per_q]),
        "correctness": mean([1.0 if r["correct"] else 0.0 for r in per_q]),
        "completeness": mean([r["completeness"] / 100 for r in per_q]),
        "answer_doc_recall": mean([r["answer_doc_recall"] for r in with_docs]),
        "extra_docs_per_question": mean([r["extra_docs"] for r in with_docs]),
        "overall_by_type": {t: round(mean(v), 4) for t, v in sorted(by_type.items())},
        "latency_ms_p50": percentile([r["latency_ms"] for r in per_q], 50),
        "latency_ms_p95": percentile([r["latency_ms"] for r in per_q], 95),
        "answer_ms_p50": percentile([r["answer_ms"] for r in per_q], 50),
        "answer_cost_usd_per_question": None if None in costs else mean(costs),
        "judge_calls_total": sum(r["judge_usage"].get("calls", 0) for r in per_q),
        "judge_tokens_total": sum(judge_tokens),
        "judge_tokens_per_question": mean(judge_tokens),
        "judge_output_tokens_total": sum(r["judge_usage"].get("output_tokens", 0) for r in per_q),
        "judge_cost_usd_total": sum(r["judge_usage"].get("cost_usd", 0.0) for r in per_q),
    }


def write_summary(path: Path, run_id: str, cfg: dict, m: dict) -> None:
    cost = m["answer_cost_usd_per_question"]
    lines = [
        f"# {run_id}",
        "",
        f"- Retriever: {cfg['retriever']} top {cfg['k']}  |  answerer: {cfg['answerer']}  |  judge: {cfg['judge']} (own judge)",
        f"- Slice: {cfg['slice']} ({m['n_questions']} questions)",
        f"- Latency = retrieval + answer, measured from {cfg['hardware']} calling the provider's free tier; judge time excluded",
        "- Own judge = the benchmark's published prompts on our judge model. Not the official score: different judge",
        "  model, no LLM re-check of gold documents, citations removed by regex. Extra docs are not LLM-checked for",
        "  'valid' extras, so they are an upper bound.",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Overall (mean correct x completeness) | {fmt(m['overall'])} |",
        f"| Correctness | {fmt(m['correctness'])} |",
        f"| Completeness | {fmt(m['completeness'])} |",
        f"| Answer doc recall (cited vs expected) | {fmt(m['answer_doc_recall'])} |",
        f"| Extra docs per question (upper bound) | {fmt(m['extra_docs_per_question'], 2)} |",
        f"| Latency p50 / p95 (ms) | {fmt(m['latency_ms_p50'], 0)} / {fmt(m['latency_ms_p95'], 0)} |",
        f"| Answer cost per question (list price, USD) | {'n/a' if cost is None else f'{cost:.5f}'} |",
        f"| Judge calls / tokens (total) | {m['judge_calls_total']} / {m['judge_tokens_total']} |",
        f"| Judge cost, whole run (list price, USD) | {m.get('judge_cost_usd_total', 0.0):.4f} |",
        "",
        "## Overall by question type",
        "",
        "| Type | Overall |",
        "| --- | --- |",
        *[f"| {t} | {v:.3f} |" for t, v in m["overall_by_type"].items()],
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id")
    ap.add_argument("--resume", help="an unfinished run folder to continue")
    ap.add_argument("--slice", choices=["dev", "full"], default="dev")
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions (measurement/testing)")
    ap.add_argument("--k", type=int, default=10, help="documents given to the answerer")
    ap.add_argument("--results-dir", default=str(ROOT / "results"))
    args = ap.parse_args()

    if args.resume:
        run_dir = Path(args.resume)
        cfg = json.loads((run_dir / "config.json").read_text())
        results_dir = run_dir.parent
    else:
        if not args.run_id:
            raise SystemExit("--run-id is required for a new run")
        results_dir = Path(args.results_dir)
        run_dir = results_dir / f"{args.run_id}__{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        cfg = {
            "run_id": args.run_id, "retriever": "keyword", "k": args.k, "slice": args.slice, "limit": args.limit,
            "answerer": resolve("answerer"), "judge": resolve("judge"),
            "max_doc_chars": answer_mod.MAX_DOC_CHARS,
            "hardware": f"laptop ({platform.processor() or platform.machine()})",
            "warmup_queries": WARMUP_QUERIES,
        }
        run_dir.mkdir(parents=True)
        (run_dir / "config.json").write_text(json.dumps(cfg, indent=2))
        (run_dir / "config.yaml").write_text("".join(f"{k}: {json.dumps(v)}\n" for k, v in cfg.items()))
        (run_dir / "command.txt").write_text(" ".join([Path(sys.executable).name, *sys.argv]) + "\n")
        prompts = run_dir / "prompts"
        prompts.mkdir()
        (prompts / "answer_system.txt").write_text(answer_mod.SYSTEM_PROMPT, encoding="utf-8")
        (prompts / "judge_correctness.txt").write_text(judge_mod.ANSWER_WHOLISTIC_EVALUATION_PROMPT, encoding="utf-8")
        (prompts / "judge_fact.txt").write_text(judge_mod.INDIVIDUAL_FACT_VALIDATOR_PROMPT, encoding="utf-8")
    if (run_dir / "metrics.json").exists():
        raise SystemExit(f"{run_dir} is finished; results are never overwritten.")

    pq_file = run_dir / "per_question.jsonl"
    done = {json.loads(l)["question_id"] for l in pq_file.open(encoding="utf-8")} if pq_file.exists() else set()
    questions = load_questions(cfg["slice"], cfg["limit"])
    todo = [q for q in questions if q["question_id"] not in done]
    print(f"{run_dir.name}: {len(done)} done, {len(todo)} to go", flush=True)

    conn = connect()
    warm_up(lambda question: search(conn, question, k=cfg["k"]))  # untimed; see run_retrieval.warm_up
    for i, q in enumerate(todo, 1):
        try:
            rec = run_one(conn, q, cfg["k"])
        except litellm.RateLimitError as e:
            print(f"\nStopped by a rate limit after {len(done) + i - 1} questions: {str(e)[:200]}")
            print(f"Progress is saved. Continue later with:\n  python evals/run_answers.py --resume {run_dir}")
            sys.exit(2)
        with pq_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"{len(done) + i}/{len(questions)} {q['question_id']} correct={rec['correct']} "
              f"complete={rec['completeness']:.0f} judge_tokens="
              f"{rec['judge_usage'].get('input_tokens', 0) + rec['judge_usage'].get('output_tokens', 0)}", flush=True)

    per_q = [json.loads(l) for l in pq_file.open(encoding="utf-8")]
    metrics = aggregate(per_q)
    with (run_dir / "submission.jsonl").open("w", encoding="utf-8") as f:  # Onyx leaderboard format
        for r in per_q:
            f.write(json.dumps({"question_id": r["question_id"], "answer": r["answer"], "document_ids": r["document_ids"]}) + "\n")
    (run_dir / "metrics.json").write_text(json.dumps({"run_folder": run_dir.name, "config": cfg, "metrics": metrics}, indent=2))
    write_summary(run_dir / "summary.md", cfg["run_id"], cfg, metrics)
    write_leaderboard(results_dir)
    print(f"saved {run_dir}")
    print(f"overall={fmt(metrics['overall'])} correct={fmt(metrics['correctness'])} complete={fmt(metrics['completeness'])} "
          f"judge_tokens/question={fmt(metrics['judge_tokens_per_question'], 0)}")


if __name__ == "__main__":
    main()
