"""Answer eval: retrieve -> answer -> judge, over the benchmark questions, scored like the leaderboard.

Overall = mean(correct x completeness), the benchmark's primary metric. Also correctness,
completeness, answer document recall, extra documents, latency p50/p95 and cost per question.

Saves progress after every question, so a run stopped by a daily rate limit resumes with
--resume <run folder>. A run folder is finished when metrics.json exists.

Two ways to get the answers:
  local (default)  R0: SQLite keyword search + one answer call, in this process (laptop).
  --api URL        Day 8: POST each question to the Groundwork API (/api/ask) and read its SSE stream, so the run
                   measures exactly what the live system serves. --pipeline hybrid = R3, --pipeline agent = R5,
                   --pipeline guarded = R6 (the answer scored is done.answer: the text after the guardrails).
                   The server's settings (GET /api/config: pipeline, budget, models, commit) go into config.json.
                   The API's rate limit must be off for the run (RATE_LIMIT_PER_IP_HOUR=0, RATE_LIMIT_PER_DAY=0).

Usage:
  python evals/run_answers.py --run-id R0-bm25                       (100-question dev slice)
  python evals/run_answers.py --run-id probe --limit 5 --results-dir <somewhere else>
  python evals/run_answers.py --resume results/R0-bm25__20261122-090000
  python evals/run_answers.py --run-id R5-agent --api http://backend:8000 --pipeline agent --hardware "..."
  python evals/run_answers.py --run-id R6-probe --api http://backend:8000 --pipeline guarded --per-type 2 ...
      (--per-type N: N questions of every type from the slice, picked with a fixed seed: a probe across all types)
  python evals/run_answers.py --run-id R3-hybrid-fixed-golden --slice golden --api http://backend:8000 ...
      (Day 10: the frozen synthetic golden set, evals/golden_set_100.json, scored the same way)
  python evals/run_answers.py --run-id R7-fast --api http://backend:8000 --pipeline fast ...
      (Day 11: cache + router + parallel search + backup model; done.route / done.cache are saved per question)
  python evals/run_answers.py --run-id R8-gemini-3-flash --api http://backend:8000 --answerer gemini/gemini-3-flash-preview
      (Day 12: the R3 pipeline with another answer model; the model must be in configs/models.yaml r8_answerers)
"""
import argparse
import json
import platform
import random
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import litellm
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_retrieval import QUESTIONS, ROOT, DEV_SLICE, WARMUP_QUERIES, fmt, mean, percentile, warm_up, write_leaderboard  # noqa: E402

from groundwork.llm import answer as answer_mod  # noqa: E402
from groundwork.llm.answer import answer, strip_citations  # noqa: E402
from groundwork.llm.gateway import resolve  # noqa: E402
from groundwork.guardrails import verify as guard_verify  # noqa: E402
from groundwork.retrieval.keyword import connect, fetch_docs, search  # noqa: E402
import judge as judge_mod  # noqa: E402
from judge import judge_completeness, judge_correctness  # noqa: E402


PROBE_SEED = 9  # fixed: a --per-type probe always picks the same questions
GOLDEN = ROOT / "evals/golden_set_100.json"  # Day 10, built by evals/make_golden.py


def load_questions(slice_name: str, limit: int, per_type: int = 0) -> list[dict]:
    if slice_name == "golden":
        meta = json.loads(GOLDEN.read_text(encoding="utf-8"))
        if meta["status"] != "frozen":
            raise SystemExit(f"{GOLDEN} is not frozen yet (hand-check first: make_golden.py apply-review)")
        rows = [{k: q[k] for k in ("question_id", "question_type", "question", "expected_doc_ids", "gold_answer",
                                   "answer_facts")} for q in meta["questions"]]
    else:
        rows = pq.read_table(
            QUESTIONS,
            columns=["question_id", "question_type", "question", "expected_doc_ids", "gold_answer", "answer_facts"],
        ).to_pylist()
    if slice_name == "dev":
        wanted = set(json.loads(DEV_SLICE.read_text())["question_ids"])
        rows = [r for r in rows if r["question_id"] in wanted]
    rows.sort(key=lambda r: r["question_id"])
    if per_type:  # stratified probe: the same N questions of every type each time (never "the first N")
        rng, picked = random.Random(PROBE_SEED), []
        for t in sorted({r["question_type"] for r in rows}):
            of_type = [r for r in rows if r["question_type"] == t]
            picked += rng.sample(of_type, min(per_type, len(of_type)))
        rows = sorted(picked, key=lambda r: r["question_id"])
    return rows[:limit] if limit else rows


class ApiError(Exception):
    """The API refused or failed a question (HTTP error or an `error` event): the run stops, resumable."""


def ask_api(url: str, question: str, pipeline: str, answerer: str | None = None) -> dict:
    """One question through POST /api/ask; reads the SSE stream to the end. Times are measured here (client side)."""
    import httpx

    t0 = time.perf_counter()
    sources, parts, done, first, checks, retracted = [], [], None, None, [], []
    body = {"question": question, "pipeline": pipeline, **({"answerer": answerer} if answerer else {})}
    with httpx.stream("POST", f"{url}/api/ask", json=body,
                      headers={"Accept": "text/event-stream"}, timeout=httpx.Timeout(10.0, read=300.0)) as r:
        if r.status_code != 200:
            raise ApiError(f"HTTP {r.status_code}: {r.read().decode(errors='replace')[:300]}")
        event, data = None, []
        for line in r.iter_lines():
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].strip())
            elif line == "" and event:
                payload = json.loads("".join(data))
                if event == "sources":
                    sources = payload["documents"]
                elif event == "token":
                    first = first or time.perf_counter()
                    parts.append(payload["text"])
                elif event == "verify":  # R6: the evidence check of the text streamed so far
                    checks.append(payload)
                elif event == "retract":  # R6: that text failed and is withdrawn; the retry streams next
                    retracted.append("".join(parts))
                    parts = []
                elif event == "done":
                    done = payload
                elif event == "error":
                    raise ApiError(f"{payload.get('message')} (trace {payload.get('trace_url')})")
                event, data = None, []
    if done is None:
        raise ApiError("stream ended without a done event")
    # R6: done.answer is the final text (it can differ from the stream when failed sentences were removed)
    return {"answer": done.get("answer", "".join(parts)), "sources": sources, "done": done,
            "checks": checks, "retracted": retracted,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "ttft_ms": round((first - t0) * 1000, 1) if first else None}


def run_one_api(url: str, pipeline: str, q: dict, answerer: str | None = None) -> dict:
    res = ask_api(url, q["question"], pipeline, answerer)
    done, llm = res["done"], res["done"]["llm"]
    rec = {"answer": res["answer"], "document_ids": done["document_ids"],
           "retrieved": [s["doc_id"] for s in res["sources"]],
           "retrieval_ms": done["timings"]["retrieve_ms"], "server_ttft_ms": done["timings"]["ttft_ms"],
           "server_total_ms": done["timings"]["total_ms"], "ttft_ms": res["ttft_ms"],
           "latency_ms": res["latency_ms"],  # client side: request sent -> done event
           "answer_ms": None,
           "answer_tokens_in": llm["input_tokens"], "answer_tokens_out": llm["output_tokens"],
           "answer_cost_usd": llm["cost_usd"], "answer_retries": llm["retries"], "llm_calls": llm.get("calls", 1),
           "answer_model": llm.get("model"), "fallback_from": llm.get("fallback_from"),
           "trace_url": done.get("trace_url")}
    if "route" in done:  # R7: which path answered (fast | agent | cache) and the cache lookup
        rec.update(route=done["route"], cache=done["cache"])
    if "agent" in done:
        a = done["agent"]
        rec.update(agent_searches=a["searches"], agent_rounds=a["planning_rounds"], agent_stop=a["stop_reason"],
                   agent_notes=a["notes"], standalone_question=a["standalone_question"])
    if "guardrails" in done:  # R6: the record, the verified quotes, every check and every withdrawn draft
        rec.update(guardrails=done["guardrails"], evidence=done["evidence"], checks=res["checks"],
                   retracted=res["retracted"])
    return score(q, rec)


def run_one(conn, q: dict, k: int) -> dict:
    t0 = time.perf_counter()
    retrieved = [h["doc_id"] for h in search(conn, q["question"], k=k)]
    docs = fetch_docs(conn, retrieved)
    t1 = time.perf_counter()
    ans = answer(q["question"], docs)
    t2 = time.perf_counter()
    llm = ans["llm"]
    return score(q, {
        "answer": ans["answer"], "document_ids": ans["document_ids"], "retrieved": retrieved,
        "retrieval_ms": round((t1 - t0) * 1000, 1),
        "answer_ms": round((t2 - t1) * 1000, 1),
        "latency_ms": round((t2 - t0) * 1000, 1),  # what a user waits: retrieval + answer (judge excluded)
        "answer_tokens_in": llm.input_tokens,
        "answer_tokens_out": llm.output_tokens,
        "answer_cost_usd": llm.cost_usd,
        "answer_retries": llm.retries,
    })


def score(q: dict, rec: dict) -> dict:
    """Judge one answer (own judge) and build its per_question.jsonl record."""
    clean = strip_citations(rec["answer"])
    corr = judge_correctness(q["question"], q["gold_answer"], clean)
    comp = judge_completeness(clean, q["answer_facts"])

    expected, cited = set(q["expected_doc_ids"]), rec["document_ids"]
    judge_usage: dict = {}
    for part in (corr["usage"], comp["usage"]):
        for key, val in part.items():
            judge_usage[key] = judge_usage.get(key, 0) + val
    retrieved = rec.pop("retrieved")
    return {
        "question_id": q["question_id"],
        "question_type": q["question_type"],
        "answer": rec.pop("answer"),
        "document_ids": rec.pop("document_ids"),
        "retrieved": retrieved,
        "retrieval_recall": len(expected & set(retrieved)) / len(expected) if expected else None,
        "expected": q["expected_doc_ids"],
        "correct": corr["correct"],
        "judge_reason": corr["reason"],
        "completeness": comp["completeness"],
        "facts_ok": comp["facts_ok"],
        "score": (1.0 if corr["correct"] else 0.0) * comp["completeness"] / 100,
        "answer_doc_recall": len(expected & set(cited)) / len(expected) if expected else None,
        "extra_docs": len(set(cited) - expected) if expected else None,
        **rec,  # timings, tokens, cost (and, through the API, the agent's searches)
        "judge_usage": judge_usage,
    }


def pct(values: list, p: float) -> float | None:
    """Percentile over the values that exist (a local run has no TTFT; an API run has no separate answer time)."""
    vals = [v for v in values if v is not None]
    return percentile(vals, p) if vals else None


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
        "answer_ms_p50": pct([r.get("answer_ms") for r in per_q], 50),
        "ttft_ms_p50": pct([r.get("ttft_ms") for r in per_q], 50),  # API runs: client side, request -> first token
        "ttft_ms_p95": pct([r.get("ttft_ms") for r in per_q], 95),
        "retrieval_recall": mean([r["retrieval_recall"] for r in with_docs if r.get("retrieval_recall") is not None]),
        "llm_calls_per_question": mean([r.get("llm_calls", 1) for r in per_q]),
        "searches_per_question": mean([len(r["agent_searches"]) for r in per_q if "agent_searches" in r]),
        "agent_stop_reasons": dict(Counter(r["agent_stop"] for r in per_q if "agent_stop" in r)),
        "agent_fallbacks": sum(1 for r in per_q for n in r.get("agent_notes", []) if "fallback" in n or "failed" in n),
        **guardrail_metrics(per_q),
        **fast_metrics(per_q),
        "answer_fallbacks": sum(1 for r in per_q if r.get("fallback_from")),
        "answer_cost_usd_per_question": None if None in costs else mean(costs),
        "judge_calls_total": sum(r["judge_usage"].get("calls", 0) for r in per_q),
        "judge_tokens_total": sum(judge_tokens),
        "judge_tokens_per_question": mean(judge_tokens),
        "judge_output_tokens_total": sum(r["judge_usage"].get("output_tokens", 0) for r in per_q),
        "judge_cost_usd_total": sum(r["judge_usage"].get("cost_usd", 0.0) for r in per_q),
    }


def fast_metrics(per_q: list[dict]) -> dict:
    """R7 only (empty for other runs): how questions were routed, the cache, and scores per path."""
    f = [r for r in per_q if "route" in r]
    if not f:
        return {}
    by_path = defaultdict(list)
    for r in f:
        by_path[r["route"]["path"]].append(r)
    sims = [r["cache"].get("best_similarity") for r in f if r["cache"].get("best_similarity") is not None]
    return {"fast": {
        "paths": {p: len(v) for p, v in sorted(by_path.items())},
        "overall_by_path": {p: round(mean([r["score"] for r in v]), 4) for p, v in sorted(by_path.items())},
        "latency_ms_p50_by_path": {p: pct([r["latency_ms"] for r in v], 50) for p, v in sorted(by_path.items())},
        "router_errors": sum(1 for r in f if r["route"].get("error")),
        "cache_hits": sum(1 for r in f if r["cache"].get("hit")),
        "cache_best_similarity_max": max(sims) if sims else None,
        "paths_by_type": {t: dict(Counter(r["route"]["path"] for r in f if r["question_type"] == t))
                          for t in sorted({r["question_type"] for r in f})},
    }}


def guardrail_metrics(per_q: list[dict]) -> dict:
    """R6 only (empty for other runs). Refusal = forced by the guardrails or written by the model itself."""
    g = [r for r in per_q if "guardrails" in r]
    if not g:
        return {}
    refused = lambda r: r["guardrails"]["outcome"] == "refused" or r["guardrails"]["model_refused"]  # noqa: E731
    nf = [r for r in g if r["question_type"] == "info_not_found"]
    answerable = [r for r in g if r["question_type"] != "info_not_found"]
    quotes = sum(r["guardrails"]["quotes"] for r in g)
    sentences = sum(r["guardrails"]["sentences"] for r in g)
    return {"guardrails": {
        "outcomes": dict(Counter(r["guardrails"]["outcome"] for r in g)),
        "passed_first_rate": mean([1.0 if r["guardrails"]["passed_first"] else 0.0 for r in g]),
        "retry_rate": mean([1.0 if r["guardrails"]["retried"] else 0.0 for r in g]),
        "quote_found_rate": sum(r["guardrails"]["quotes_found"] for r in g) / quotes if quotes else None,
        "sentence_supported_rate": (sum(r["guardrails"]["sentences_supported"] for r in g) / sentences
                                    if sentences else None),
        "refusal_rate": mean([1.0 if refused(r) else 0.0 for r in g]),
        "refused_info_not_found": f"{sum(refused(r) for r in nf)}/{len(nf)}",
        "refused_answerable": f"{sum(refused(r) for r in answerable)}/{len(answerable)}",
        "verifier_errors": sum(1 for r in g if r["guardrails"]["verifier_error"]),
        "verify_ms_p50": pct([r["guardrails"]["verify_ms"] for r in g], 50),
        "verifier_tokens_per_question": mean([r["guardrails"]["verifier_tokens"] for r in g]),
    }}


def write_summary(path: Path, run_id: str, cfg: dict, m: dict) -> None:
    cost = m["answer_cost_usd_per_question"]
    lines = [
        f"# {run_id}",
        "",
        f"- Retriever: {cfg['retriever']} top {cfg['k']}  |  answerer: {cfg['answerer']}  |  judge: {cfg['judge']} (own judge)",
        f"- Slice: {cfg['slice']} ({m['n_questions']} questions)",
        (f"- Latency = request sent -> done event, measured by the harness calling the API ({cfg['api']}, "
         f"commit {cfg['server'].get('commit')}) on {cfg['hardware']}; models on the provider's free tier; judge time excluded"
         if cfg.get("api") else
         f"- Latency = retrieval + answer, measured from {cfg['hardware']} calling the provider's free tier; judge time excluded"),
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
        *([f"| TTFT p50 / p95 (ms) | {fmt(m['ttft_ms_p50'], 0)} / {fmt(m['ttft_ms_p95'], 0)} |"]
          if m.get("ttft_ms_p50") is not None else []),
        *([f"| Retrieval recall (top {cfg['k']} sources vs expected) | {fmt(m['retrieval_recall'])} |"]
          if m.get("retrieval_recall") is not None else []),
        *([f"| LLM calls per question | {fmt(m['llm_calls_per_question'], 2)} |"] if cfg.get("api") else []),
        *([f"| Searches per question (agent) | {fmt(m['searches_per_question'], 2)} |",
           f"| Agent stop reasons | {m['agent_stop_reasons']} |",
           f"| Agent fallbacks / failed steps | {m['agent_fallbacks']} |"]
          if m.get("searches_per_question") is not None else []),
        *guardrail_rows(m.get("guardrails")),
        *fast_rows(m.get("fast")),
        *([f"| Answers from the backup model | {m['answer_fallbacks']} |"] if cfg.get("api") else []),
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


def fast_rows(f: dict | None) -> list[str]:
    if not f:
        return []
    return [f"| Paths (router) | {f['paths']} |",
            f"| Overall by path | {f['overall_by_path']} |",
            f"| Latency p50 by path (ms) | {f['latency_ms_p50_by_path']} |",
            f"| Router errors (sent to the fast path) | {f['router_errors']} |",
            f"| Cache hits (distinct questions; should be 0) | {f['cache_hits']} |",
            f"| Highest cache similarity seen | {fmt(f['cache_best_similarity_max'])} |"]


def guardrail_rows(g: dict | None) -> list[str]:
    if not g:
        return []
    return [f"| Guardrail outcomes | {g['outcomes']} |",
            f"| Passed the check first time | {fmt(g['passed_first_rate'])} |",
            f"| Retried once | {fmt(g['retry_rate'])} |",
            f"| Quotes found word for word | {fmt(g['quote_found_rate'])} |",
            f"| Sentences supported (final answers) | {fmt(g['sentence_supported_rate'])} |",
            f"| Refused: info_not_found / answerable | {g['refused_info_not_found']} / {g['refused_answerable']} |",
            f"| Verifier errors (answer kept, unverified) | {g['verifier_errors']} |",
            f"| Verify time p50 (ms) | {fmt(g['verify_ms_p50'], 0)} |"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id")
    ap.add_argument("--resume", help="an unfinished run folder to continue")
    ap.add_argument("--slice", choices=["dev", "full", "golden"], default="dev")
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions (measurement/testing)")
    ap.add_argument("--k", type=int, default=10, help="documents given to the answerer")
    ap.add_argument("--results-dir", default=str(ROOT / "results"))
    ap.add_argument("--api", default="", help="Groundwork API base URL, e.g. http://backend:8000 (Day 8)")
    ap.add_argument("--pipeline", choices=["hybrid", "agent", "guarded", "fast"], default="hybrid",
                    help="with --api: R3, R5, R6 or R7")
    ap.add_argument("--answerer", default="", help="with --api, hybrid pipeline: another answer model (R8)")
    ap.add_argument("--per-type", type=int, default=0, help="probe: N questions of every type (fixed seed)")
    ap.add_argument("--hardware", default="", help="where the run (and, with --api, the API) runs")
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
            "per_type": args.per_type, "probe_seed": PROBE_SEED if args.per_type else None,
            "answerer": resolve("answerer"), "judge": resolve("judge"),
            "max_doc_chars": answer_mod.MAX_DOC_CHARS,
            "hardware": args.hardware or f"laptop ({platform.processor() or platform.machine()})",
            "warmup_queries": WARMUP_QUERIES,
        }
        if args.api:
            import httpx

            api = args.api.rstrip("/")
            server = httpx.get(f"{api}/api/config", timeout=10).raise_for_status().json()
            if args.pipeline not in server["pipelines"]:
                raise SystemExit(f"the API at {api} does not serve the {args.pipeline} pipeline")
            if args.answerer and args.answerer not in server.get("r8_answerers", []):
                raise SystemExit(f"the API at {api} does not offer the answer model {args.answerer}")
            cfg.update(retriever=f"API pipeline {args.pipeline}", api=api, pipeline=args.pipeline,
                       answerer=args.answerer or server["answerer"], answerer_override=args.answerer or None,
                       server=server, warmup_queries=0, k=server["pipelines"][args.pipeline].get("k", args.k))
        run_dir.mkdir(parents=True)
        (run_dir / "config.json").write_text(json.dumps(cfg, indent=2))
        (run_dir / "config.yaml").write_text("".join(f"{k}: {json.dumps(v)}\n" for k, v in cfg.items()))
        (run_dir / "command.txt").write_text(" ".join([Path(sys.executable).name, *sys.argv]) + "\n")
        prompts = run_dir / "prompts"
        prompts.mkdir()
        guarded = cfg.get("pipeline") == "guarded"
        (prompts / "answer_system.txt").write_text(
            answer_mod.GUARDED_SYSTEM_PROMPT if guarded else answer_mod.SYSTEM_PROMPT, encoding="utf-8")
        if guarded:
            (prompts / "verifier_support.txt").write_text(guard_verify.SUPPORT_PROMPT, encoding="utf-8")
        (prompts / "judge_correctness.txt").write_text(judge_mod.ANSWER_WHOLISTIC_EVALUATION_PROMPT, encoding="utf-8")
        (prompts / "judge_fact.txt").write_text(judge_mod.INDIVIDUAL_FACT_VALIDATOR_PROMPT, encoding="utf-8")
    if (run_dir / "metrics.json").exists():
        raise SystemExit(f"{run_dir} is finished; results are never overwritten.")

    pq_file = run_dir / "per_question.jsonl"
    done = {json.loads(l)["question_id"] for l in pq_file.open(encoding="utf-8")} if pq_file.exists() else set()
    questions = load_questions(cfg["slice"], cfg["limit"], cfg.get("per_type", 0))
    todo = [q for q in questions if q["question_id"] not in done]
    print(f"{run_dir.name}: {len(done)} done, {len(todo)} to go", flush=True)

    if cfg.get("api"):  # the API is a long-running server: its caches are already warm, no warm-up questions
        get_record = lambda q: run_one_api(cfg["api"], cfg["pipeline"], q, cfg.get("answerer_override"))  # noqa: E731
    else:
        conn = connect()
        warm_up(lambda question: search(conn, question, k=cfg["k"]))  # untimed; see run_retrieval.warm_up
        get_record = lambda q: run_one(conn, q, cfg["k"])  # noqa: E731
    for i, q in enumerate(todo, 1):
        try:
            rec = get_record(q)
        except (litellm.RateLimitError, ApiError) as e:
            print(f"\nStopped after {len(done) + i - 1} questions: {type(e).__name__}: {str(e)[:300]}")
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
