"""Golden set (Day 10): ~100 synthetic questions written by an LLM from real corpus documents, a hand-checked sample.

Why: the 100-question dev slice is the benchmark's own. A second, independent set shows whether a score holds on
questions we never looked at while tuning. Every question keeps the benchmark's fields (question, gold_answer,
answer_facts, expected_doc_ids), so run_answers.py and the own judge score it exactly like the dev slice.

Three steps (each one a command; files are never overwritten once the set is frozen):
  generate      pick documents (fixed seed, every source type, none of the 500 benchmark questions' documents), ask the
                generator model for one question of a given type per document, keep only candidates that pass the
                checks in code (below). Saves data/golden/candidates.jsonl, resumable.
  select        20 passing candidates per type (fixed seed) -> evals/golden_set_100.json (status "draft") and
                evals/golden_review.md: 25 of them (5 per type) for the owner to hand-check.
  apply-review  reads the verdicts in golden_review.md; a dropped question is replaced by a spare candidate of the
                same type; the set is frozen (status "frozen") with the accept rate. run_answers.py --slice golden
                runs only a frozen set.

Checks in code (a candidate failing any of them is not used):
  - the evidence quote is found word for word in the part of the document the answerer reads (first 8,000 chars)
  - the question does not copy the document title or quote a long run of the document's words
  - info_not_found: the invented detail (a phrase that any answering document would have to contain) appears in
    none of the 511,962 documents (case-insensitive substring search over the whole corpus)
  - no duplicate questions

Types (5 x 20). The benchmark's other types (completeness, conflicting_info, project_related, high_level...) need
several documents chosen together, which a one-document generator can't check; they stay benchmark-only.
  basic                     one fact, asked plainly
  semantic                  the same kind of fact, asked in different words than the document uses
  intra_document_reasoning  combines two or more facts from different parts of the one document
  constrained               includes a condition (date, region, customer, environment...) that picks out this case
  info_not_found            asks for a specific detail no document contains; the right answer says so

Usage (on the VM, in a container on the compose network; the generator is the "generator" role in models.yaml):
  python -I evals/make_golden.py generate
  python -I evals/make_golden.py select
  python -I evals/make_golden.py apply-review
"""
import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from groundwork.guardrails.quotes import normalize, quote_found  # noqa: E402
from groundwork.llm.answer import MAX_DOC_CHARS  # noqa: E402
import litellm  # noqa: E402

from groundwork.llm.gateway import complete, resolve  # noqa: E402

# The corpus file: laptop layout first, then the VM's (the VM holds the documents file at data/test.parquet).
DOCS = next((p for p in (ROOT / "data/EnterpriseRAG-Bench/data/documents/test.parquet", ROOT / "data/test.parquet")
             if p.exists()), ROOT / "data/test.parquet")
QUESTIONS = ROOT / "data/EnterpriseRAG-Bench/data/questions/test.parquet"
WORK = ROOT / "data/golden"
CANDIDATES = WORK / "candidates.jsonl"
GOLDEN = ROOT / "evals/golden_set_100.json"
REVIEW = ROOT / "evals/golden_review.md"

SEED = 10  # Day 10
TYPES = ("basic", "semantic", "intra_document_reasoning", "constrained", "info_not_found")
PER_TYPE = 20
CANDIDATES_PER_TYPE = 32  # ~60% pass the checks in trials; spares replace questions dropped in the hand-check
REVIEW_PER_TYPE = 5
MIN_CHARS, MAX_CHARS = 1_200, 20_000  # skip stubs (nothing to ask) and giants (the answerer reads 8,000 chars)
GENERATOR = "generator"  # role in configs/models.yaml
# qwen3 models think out loud by default; the question is all we need (and thinking tokens use the 8K/minute)
GEN_KWARGS = {"reasoning_effort": "none"} if "qwen" in resolve(GENERATOR) else {}

# info_not_found: the benchmark's own fixed gold answer and fact for this type (copied from its questions file at
# run time, so they stay word for word the same and the judge treats both sets alike).
NOT_FOUND_TYPE = "info_not_found"

TYPE_RULES = {
    "basic": "Ask for one specific fact stated in the document (a name, number, date, decision, cause or fix).",
    "semantic": ("Ask for one specific fact stated in the document, but word the question differently from the "
                 "document: use synonyms and a description of the situation instead of the document's own key terms. "
                 "Someone who knows the situation would still recognise it."),
    "intra_document_reasoning": ("Ask a question whose answer needs two or three facts from different parts of the "
                                 "document put together (for example a value and how far it is from a target, or a "
                                 "cause, its effect and who owns the follow-up)."),
    "constrained": ("Ask about one specific case and include a condition that picks it out from similar cases "
                    "(a month and year, a region, a customer type, an environment such as staging or production, "
                    "a version). The condition must be stated in the document."),
    "info_not_found": ("Ask for a specific detail about the document's topic that the document does NOT contain and "
                       "that no company document is likely to contain: invent one precise thing (a named setting, "
                       "a field, a policy, a figure) that sounds plausible next to the real topic. Put that invented "
                       "thing in `missing_phrase` exactly as it appears in the question (2 to 5 words, unusual enough "
                       "that it would only appear in a document that answers the question)."),
}

PROMPT = """You write evaluation questions for a question-answering system over a company's internal documents \
(chat, email, tickets, docs, CRM, meeting notes). The system will search ~500,000 documents, so the question must \
carry enough context to identify the situation (product area, customer type, incident, project, time), the way an \
employee would ask a colleague. Do not mention the document itself ("in this email", "according to the doc"), \
its id, or its exact title.

Question type: {qtype}
Rule for this type: {rule}

Write in the style of these real examples (other documents, not this one):
{examples}

Return only a JSON object with these fields:
{{
  "question": "the question",
  "gold_answer": "a short, complete answer using only the document{nf_answer}",
  "answer_facts": ["each separate fact a complete answer must contain, one short sentence each"{nf_facts}],
  "evidence_quote": "one sentence or line copied word for word from the document that supports the answer \
(at least 6 words, do not change or shorten it){nf_quote}"{nf_field}
}}

<document source="{source}" title="{title}">
{content}
</document>"""

NF_EXTRA = {
    "nf_answer": " (for info_not_found: say what the documents do say about the topic and that the asked detail is "
                 "not given)",
    "nf_facts": "",
    "nf_quote": "; for info_not_found: a line about the real topic the question builds on",
    "nf_field": ',\n  "missing_phrase": "the invented detail, word for word as in the question"',
}


def log(msg: str) -> None:
    print(msg, flush=True)


def load_examples() -> dict[str, list[str]]:
    """Two benchmark questions per type as style examples (question text only; never their documents)."""
    rows = pq.read_table(QUESTIONS, columns=["question_type", "question"]).to_pylist()
    rng, out = random.Random(SEED), {}
    for t in TYPES:
        qs = sorted(r["question"] for r in rows if r["question_type"] == t)
        out[t] = rng.sample(qs, 2)
    return out


def not_found_gold() -> tuple[str, list[str]]:
    rows = pq.read_table(QUESTIONS, columns=["question_type", "gold_answer", "answer_facts"]).to_pylist()
    r = next(r for r in rows if r["question_type"] == NOT_FOUND_TYPE)
    return r["gold_answer"], list(r["answer_facts"])


def pick_documents(n_per_type: int) -> list[dict]:
    """Fixed-seed sample spread over every source type, skipping the benchmark questions' documents, the four
    doc_ids that are used twice in the corpus, and documents outside MIN_CHARS..MAX_CHARS."""
    meta = pq.read_table(DOCS, columns=["doc_id", "source_type"])
    lengths = pc.utf8_length(pq.read_table(DOCS, columns=["content"])["content"])
    meta = meta.append_column("chars", lengths)
    ids = meta["doc_id"].to_pylist()
    reused = {i for i, c in Counter(ids).items() if c > 1}
    expected = {d for row in pq.read_table(QUESTIONS, columns=["expected_doc_ids"]).to_pylist()
                for d in row["expected_doc_ids"]}
    by_source = defaultdict(list)
    for doc_id, source, chars in zip(ids, meta["source_type"].to_pylist(), meta["chars"].to_pylist()):
        if doc_id not in reused and doc_id not in expected and MIN_CHARS <= chars <= MAX_CHARS:
            by_source[source].append(doc_id)
    rng = random.Random(SEED)
    sources = sorted(by_source)
    for s in sources:
        by_source[s].sort()
        rng.shuffle(by_source[s])
    total = n_per_type * len(TYPES)
    picked = []  # round-robin over sources: every type gets a mix of chat, email, tickets, docs...
    while len(picked) < total:
        for s in sources:
            if len(picked) < total and by_source[s]:
                picked.append(by_source[s].pop())
    wanted = set(picked)
    table = pq.read_table(DOCS, filters=[("doc_id", "in", list(wanted))]).to_pylist()
    docs = {r["doc_id"]: r for r in table}
    plan = [{"doc_id": d, "type": TYPES[i % len(TYPES)]} for i, d in enumerate(picked)]
    for p in plan:
        p["doc"] = docs[p["doc_id"]]
    return plan


def parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        data = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def long_copy(question: str, content: str, words: int = 8) -> bool:
    """True if the question copies a run of `words` or more consecutive words from the document."""
    q = normalize(question).split()
    c = " " + normalize(content) + " "
    return any(" " + " ".join(q[i:i + words]) + " " in c for i in range(len(q) - words + 1))


PHRASE_REASON = "missing_phrase absent or not 2-6 words"


def valid_phrase(phrase) -> bool:
    """2-6 words, or one identifier-like token of 8+ characters (a setting name such as kv_cache_eviction_ttl_ms):
    distinctive enough that only a document answering the question would contain it."""
    if not isinstance(phrase, str) or not phrase.strip():
        return False
    words = phrase.split()
    if 2 <= len(words) <= 6:
        return True
    return len(words) == 1 and len(phrase) >= 8 and any(ch in phrase for ch in "_-.")


def check(cand: dict, doc: dict, qtype: str) -> list[str]:
    """Reasons this candidate can't be used (empty = it passes)."""
    reasons = []
    for f in ("question", "gold_answer", "evidence_quote"):
        if not isinstance(cand.get(f), str) or not cand[f].strip():
            reasons.append(f"missing {f}")
    if not isinstance(cand.get("answer_facts"), list) or not cand["answer_facts"]:
        reasons.append("missing answer_facts")
    if reasons:
        return reasons
    readable = doc["content"][:MAX_DOC_CHARS]
    if len(normalize(cand["evidence_quote"]).split()) < 6 or not quote_found(cand["evidence_quote"], readable):
        reasons.append("evidence quote not found word for word in the first 8,000 characters")
    title = normalize(doc["title"] or "")
    if len(title.split()) >= 4 and title in normalize(cand["question"]):
        reasons.append("question copies the document title")
    if long_copy(cand["question"], readable):
        reasons.append("question copies 8+ consecutive words of the document")
    if "dsid_" in cand["question"]:
        reasons.append("question contains a document id")
    if qtype == NOT_FOUND_TYPE:
        phrase = cand.get("missing_phrase")
        if not valid_phrase(phrase):
            reasons.append(PHRASE_REASON)
        elif normalize(phrase) not in normalize(cand["question"]):
            reasons.append("missing_phrase is not in the question")
    return reasons


def generate(args) -> None:
    global CANDIDATES
    if args.out:  # smoke test: a few documents into another file
        CANDIDATES = Path(args.out)
    CANDIDATES.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in CANDIDATES.open(encoding="utf-8")] if CANDIDATES.exists() else []
    # A document whose call failed on a rate limit gets another try: drop its record before resuming.
    kept = [r for r in rows if "RateLimitError" not in (r.get("error") or "")]
    if len(kept) < len(rows):
        with CANDIDATES.open("w", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in kept)
        log(f"{len(rows) - len(kept)} documents that hit a rate limit will be tried again")
    done = {r["doc_id"] for r in kept}
    plan = pick_documents(CANDIDATES_PER_TYPE)
    examples = load_examples()
    todo = [p for p in plan if p["doc_id"] not in done]
    if args.limit:
        todo = todo[:args.limit * len(TYPES)]  # the plan cycles through the types, so this is N of each
    log(f"generator {resolve(GENERATOR)}: {len(plan)} documents planned, {len(done)} done, {len(todo)} to go")
    for i, p in enumerate(todo, 1):
        doc, qtype = p["doc"], p["type"]
        extra = NF_EXTRA if qtype == NOT_FOUND_TYPE else {k: "" for k in NF_EXTRA}
        prompt = PROMPT.format(qtype=qtype, rule=TYPE_RULES[qtype],
                               examples="\n".join(f"- {e}" for e in examples[qtype]),
                               source=doc["source_type"], title=doc["title"],
                               content=doc["content"][:MAX_DOC_CHARS], **extra)
        rec = {"doc_id": doc["doc_id"], "source_type": doc["source_type"], "title": doc["title"], "type": qtype,
               "generator": resolve(GENERATOR)}
        try:
            res = complete(GENERATOR, [{"role": "user", "content": prompt}], response_format={"type": "json_object"},
                           **GEN_KWARGS)
            cand = parse_json(res.text)
            rec["tokens"] = res.input_tokens + res.output_tokens
        except litellm.RateLimitError as e:  # still limited after the gateway's retries: a daily limit. Stop here;
            # nothing is written for this document, so the next run starts with it.
            log(f"stopped at {len(done) + i - 1}/{len(plan)}: rate limit ({str(e)[:300]})")
            log("Progress is saved. Run the same command again after the limit resets.")
            sys.exit(2)
        except Exception as e:  # one failed call costs one candidate, not the run
            cand, rec["error"] = None, f"{type(e).__name__}: {str(e)[:200]}"
        if cand and isinstance(cand.get("question"), str):  # the model sometimes bolds the invented detail
            cand["question"] = cand["question"].replace("**", "").replace("__", "").strip()
            if isinstance(cand.get("missing_phrase"), str):
                cand["missing_phrase"] = cand["missing_phrase"].replace("**", "").strip()
        rec["candidate"] = cand
        rec["reasons"] = check(cand, doc, qtype) if cand else ["no JSON from the generator"]
        with CANDIDATES.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        log(f"{len(done) + i}/{len(plan)} {qtype} {doc['source_type']} -> "
            f"{'ok' if not rec['reasons'] else '; '.join(rec['reasons'])}")
    absence_check()


def absence_check() -> None:
    """info_not_found: the invented phrase must occur in no document. One pass over the whole corpus's text."""
    rows = [json.loads(l) for l in CANDIDATES.open(encoding="utf-8")]
    for r in rows:  # candidates written before the identifier rule (valid_phrase) was added: check them again
        if (r["type"] == NOT_FOUND_TYPE and r["reasons"] == [PHRASE_REASON]
                and valid_phrase((r.get("candidate") or {}).get("missing_phrase"))):
            r["reasons"] = []
    todo = [r for r in rows if r["type"] == NOT_FOUND_TYPE and not r["reasons"] and "absent" not in r]
    if not todo:
        return
    log(f"absence check: {len(todo)} phrases over every document")
    content = pq.read_table(DOCS, columns=["content"])["content"]
    for r in todo:
        phrase = r["candidate"]["missing_phrase"]
        hits = pc.sum(pc.match_substring(content, phrase, ignore_case=True)).as_py() or 0
        r["absent"] = hits == 0
        r["phrase_hits"] = hits
        if hits:
            r["reasons"] = [f"missing_phrase found in {hits} documents"]
        log(f"  {phrase!r}: {hits} documents")
    with CANDIDATES.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def to_question(r: dict, n: int, nf_gold: tuple[str, list[str]]) -> dict:
    c = r["candidate"]
    nf = r["type"] == NOT_FOUND_TYPE
    return {
        "question_id": f"gld_{n:03d}", "question_type": r["type"], "question": c["question"].strip(),
        "expected_doc_ids": [] if nf else [r["doc_id"]],
        "gold_answer": nf_gold[0] if nf else c["gold_answer"].strip(),
        "answer_facts": nf_gold[1] if nf else [str(f).strip() for f in c["answer_facts"] if str(f).strip()],
        # provenance (not used by the judge): where the question came from and the quote that supports it
        "source_doc_id": r["doc_id"], "source_type": r["source_type"], "doc_title": r["title"],
        "evidence_quote": c["evidence_quote"], "generator_answer": c["gold_answer"],
        **({"missing_phrase": c["missing_phrase"]} if nf else {}),
    }


def passing_by_type() -> dict[str, list[dict]]:
    rows = [json.loads(l) for l in CANDIDATES.open(encoding="utf-8")]
    seen, out = set(), defaultdict(list)
    for r in rows:
        if r["reasons"] or (r["type"] == NOT_FOUND_TYPE and not r.get("absent")):
            continue
        key = normalize(r["candidate"]["question"])
        if key in seen:
            continue
        seen.add(key)
        out[r["type"]].append(r)
    for t in out:
        out[t].sort(key=lambda r: r["doc_id"])
    return out


def select(args) -> None:
    if GOLDEN.exists() and json.loads(GOLDEN.read_text())["status"] == "frozen":
        raise SystemExit(f"{GOLDEN} is frozen; it never changes.")
    passing, rng = passing_by_type(), random.Random(SEED)
    short = {t: len(passing.get(t, [])) for t in TYPES if len(passing.get(t, [])) < PER_TYPE}
    if short:
        raise SystemExit(f"not enough passing candidates for {short}; run generate with more documents")
    nf_gold = not_found_gold()
    chosen, spares, review_ids = [], {}, []
    for t in TYPES:
        pool = passing[t][:]
        rng.shuffle(pool)
        chosen += pool[:PER_TYPE]
        spares[t] = [r["doc_id"] for r in pool[PER_TYPE:]]
    questions = [to_question(r, n, nf_gold) for n, r in enumerate(chosen, 1)]
    for t in TYPES:
        of_type = [q["question_id"] for q in questions if q["question_type"] == t]
        review_ids += rng.sample(of_type, REVIEW_PER_TYPE)
    stats = Counter()
    for l in CANDIDATES.open(encoding="utf-8"):
        r = json.loads(l)
        stats["generated"] += 1
        stats["passed_checks"] += not r["reasons"] and (r["type"] != NOT_FOUND_TYPE or r.get("absent", False))
    meta = {"status": "draft", "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "generator": json.loads(CANDIDATES.open(encoding="utf-8").readline())["generator"], "seed": SEED,
            "per_type": PER_TYPE, "candidates": dict(stats), "review_ids": sorted(review_ids),
            "spares": spares, "questions": questions}
    GOLDEN.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    write_review(questions, sorted(review_ids))
    log(f"wrote {GOLDEN} ({len(questions)} questions, draft) and {REVIEW} ({len(review_ids)} to hand-check)")
    log(f"candidates: {dict(stats)}")


def write_review(questions: list[dict], review_ids: list[str]) -> None:
    docs = {r["doc_id"]: r for r in pq.read_table(
        DOCS, filters=[("doc_id", "in", [q["source_doc_id"] for q in questions if q["question_id"] in review_ids])]
    ).to_pylist()}
    lines = ["# Golden set hand-check", "",
             "For each question below, read the question, the answer and the document excerpt. Then change the",
             "`Verdict:` line to one of:", "",
             "- `keep`: the question is clear, the answer is right and complete, and it is answerable from the document",
             "  (for info_not_found: the document really does not give the asked detail).",
             "- `drop`: anything wrong (ambiguous question, wrong or incomplete answer, a fact that is not in the",
             "  document, or the question gives the answer away). Add a few words after `drop:` saying why.", "",
             "Leave the rest of the file as it is. Then tell Claude \"review done\".", ""]
    for q in questions:
        if q["question_id"] not in review_ids:
            continue
        d = docs[q["source_doc_id"]]
        excerpt = d["content"][:MAX_DOC_CHARS].strip()
        lines += [f"## {q['question_id']} ({q['question_type']}, {q['source_type']})", "",
                  f"**Question:** {q['question']}", "",
                  f"**Answer:** {q['generator_answer'] if q['question_type'] == NOT_FOUND_TYPE else q['gold_answer']}",
                  "", "**Facts the judge checks:**", *[f"- {f}" for f in q["answer_facts"]], "",
                  f"**Supporting quote:** \"{q['evidence_quote']}\"", "",
                  *([f"**Invented detail (found in 0 of 511,962 documents):** {q['missing_phrase']}", ""]
                    if "missing_phrase" in q else []),
                  f"<details><summary>Document: {d['title']} ({len(d['content']):,} chars, first 8,000 shown)"
                  "</summary>", "", "```text", excerpt.replace("```", "'''"), "```", "</details>", "",
                  "Verdict: TODO", ""]
    REVIEW.write_text("\n".join(lines), encoding="utf-8")


VERDICT = re.compile(r"^## (gld_\d{3}) .*?^Verdict:\s*(.+?)\s*$", re.MULTILINE | re.DOTALL)


def apply_review(args) -> None:
    meta = json.loads(GOLDEN.read_text(encoding="utf-8"))
    if meta["status"] == "frozen":
        raise SystemExit(f"{GOLDEN} is already frozen.")
    verdicts = {qid: v for qid, v in VERDICT.findall(REVIEW.read_text(encoding="utf-8"))}
    missing = [q for q in meta["review_ids"] if not re.match(r"(?i)^(keep|drop)\b", verdicts.get(q, ""))]
    if missing:
        raise SystemExit(f"no keep/drop verdict yet for: {', '.join(missing)}")
    dropped = {q: v for q, v in verdicts.items() if v.lower().startswith("drop")}
    passing = {t: {r["doc_id"]: r for r in rs} for t, rs in passing_by_type().items()}
    nf_gold = not_found_gold()
    questions = []
    for q in meta["questions"]:
        if q["question_id"] in dropped:
            t = q["question_type"]
            if not meta["spares"][t]:
                raise SystemExit(f"no spare {t} candidate left to replace {q['question_id']}")
            spare = passing[t][meta["spares"][t].pop(0)]
            new = to_question(spare, int(q["question_id"][4:]), nf_gold)
            new["replaces_dropped"] = {"doc_id": q["source_doc_id"], "reason": dropped[q["question_id"]]}
            questions.append(new)
        else:
            questions.append(q)
    n = len(meta["review_ids"])
    meta.update(status="frozen", frozen=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                questions=questions,
                hand_check={"reviewed": n, "kept": n - len(dropped), "dropped": len(dropped),
                            "accept_rate": round((n - len(dropped)) / n, 3),
                            "dropped_reasons": dropped,
                            "note": "dropped questions were replaced by spare candidates that passed the code checks "
                                    "but were not hand-checked"})
    GOLDEN.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"frozen: {GOLDEN}; hand-check kept {n - len(dropped)}/{n} ({meta['hand_check']['accept_rate']:.0%})")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--limit", type=int, default=0, help="smoke test: only the first N documents of each type")
    g.add_argument("--out", default="", help="smoke test: candidates file (default data/golden/candidates.jsonl)")
    sub.add_parser("select")
    sub.add_parser("apply-review")
    args = ap.parse_args()
    {"generate": generate, "select": select, "apply-review": apply_review}[args.cmd](args)


if __name__ == "__main__":
    main()
