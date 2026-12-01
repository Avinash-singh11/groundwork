"""R6 guardrails tests: the quote check, sentence split and pruning (pure code), the support judge's parsing, and the
API's guarded pipeline end to end with a fake answer model and a fake verifier (no database, no quota).
Run: python -I -m pytest backend/tests -q
"""
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/, so `groundwork` imports under python -I
sys.path.insert(0, str(Path(__file__).resolve().parent))
from groundwork.api.main import Services, create_app  # noqa: E402
from groundwork.guardrails import quotes as gq  # noqa: E402
from groundwork.guardrails import verify as gv  # noqa: E402
from groundwork.llm.answer import GUARDED_SYSTEM_PROMPT, strip_citations  # noqa: E402
from groundwork.llm.gateway import LLMResult  # noqa: E402
from groundwork.observability.tracing import step  # noqa: E402

from test_api import FakeLangfuse, FakeStream, parse_sse  # noqa: E402

A = "dsid_" + "a" * 32
B = "dsid_" + "b" * 32
DOC_A = "Rollback owner for perf-canary: Priya Shah, platform team.\nThe rollback takes about 15 minutes end to end."
DOC_B = "Q3 budget for the canary fleet is 40,000 USD, approved by finance on 2026-07-01."
DOCS = [{"doc_id": A, "source_type": "slack", "title": "A", "content": DOC_A},
        {"doc_id": B, "source_type": "gmail", "title": "B", "content": DOC_B}]

GOOD = (f"Priya Shah owns the perf-canary rollback [{A}]. The budget is 40,000 USD [{B}].\n\n"
        "EVIDENCE:\n"
        f'[{A}] "Rollback owner for perf-canary: Priya Shah, platform team."\n'
        f'[{B}] "Q3 budget for the canary fleet is 40,000 USD"')
BAD = (f"Raj owns the perf-canary rollback [{A}]. The budget is 40,000 USD [{B}].\n\n"
       "EVIDENCE:\n"
       f'[{A}] "Rollback owner for perf-canary: Raj, platform team."\n'
       f'[{B}] "Q3 budget for the canary fleet is 40,000 USD"')


# ---- quotes.py (code only) ----

def test_split_answer_separates_body_and_quotes():
    body, quotes = gq.split_answer(GOOD)
    assert body.startswith("Priya Shah owns") and "EVIDENCE" not in body
    assert [(q.doc_id, q.text) for q in quotes] == [
        (A, "Rollback owner for perf-canary: Priya Shah, platform team."), (B, "Q3 budget for the canary fleet is 40,000 USD")]


def test_split_answer_accepts_markdown_marker_and_list_lines():
    text = f'Answer [{A}].\n\n**Evidence:**\n- [{A}]: “Rollback owner for perf-canary: Priya Shah”\n'
    body, quotes = gq.split_answer(text)
    assert body == f"Answer [{A}]." and quotes[0].text == "Rollback owner for perf-canary: Priya Shah"


def test_no_evidence_block_means_no_quotes():
    assert gq.split_answer(f"Just an answer [{A}].") == (f"Just an answer [{A}].", [])


def test_quote_check_found_short_missing_and_not_retrieved():
    quotes = [gq.Quote(A, "rollback OWNER for perf canary:  Priya Shah"),  # case, spacing, punctuation differ
              gq.Quote(A, "Priya Shah"),  # too short to prove anything
              gq.Quote(A, "Rollback owner for perf-canary: Raj Kumar"),  # words changed
              gq.Quote("dsid_" + "c" * 32, "Rollback owner for perf-canary: Priya Shah")]  # doc never retrieved
    gq.check_quotes(quotes, DOCS)
    assert [q.found for q in quotes] == [True, False, False, False]
    assert [q.reason.split(" (")[0] for q in quotes] == ["", "too short", "not in document", "document not retrieved"]


BUCKETS = ("Prompt length buckets are defined in **tokens** (not characters):\n"
           "- `short`: `<128`\n- `medium`: `128–1024`\n- `long`: `>1024`\n| p99 | 1280 ms |")


def test_short_quote_that_is_a_whole_line_is_found():
    """R6 probe regression (qst_0424): exact list lines were rejected as too short and the right answer refused."""
    docs = [{"doc_id": A, "content": BUCKETS}]
    quotes = [gq.Quote(A, "- short: <128"), gq.Quote(A, "- medium: `128–1024`"), gq.Quote(A, "long: >1024")]
    assert [q.found for q in gq.check_quotes(quotes, docs)] == [True, True, True]


def test_short_fragment_of_a_line_is_still_rejected():
    docs = [{"doc_id": A, "content": DOC_A}]
    q = gq.check_quotes([gq.Quote(A, "Priya Shah, platform team")], docs)[0]  # 4 words, not a whole line
    assert not q.found and "not a whole line" in q.reason
    one_word = gq.check_quotes([gq.Quote(A, "short")], [{"doc_id": A, "content": "short\nlong"}])[0]
    assert not one_word.found  # a one-word line proves nothing


def test_comparison_symbols_and_number_boundaries_count():
    docs = [{"doc_id": A, "content": BUCKETS}]
    flipped = gq.check_quotes([gq.Quote(A, "short: >128"), gq.Quote(A, "long: <1024")], docs)
    assert [q.found for q in flipped] == [False, False]  # "<" and ">" are not the same fact
    assert not gq.quote_found("p99 128", "| p99 | 1280 ms |")  # a number never matches inside a longer one
    assert gq.quote_found("short: < 128", "- `short`: `<128`")  # spacing around symbols doesn't matter


def test_quote_across_a_line_break_is_found():
    q = gq.check_quotes([gq.Quote(A, "Priya Shah, platform team. The rollback takes about 15 minutes")], DOCS)[0]
    assert q.found


def test_reused_doc_id_checks_both_documents():
    docs = DOCS + [{"doc_id": A, "source_type": "jira", "title": "A2", "content": "A second document under the same id."}]
    assert gq.check_quotes([gq.Quote(A, "A second document under the same id")], docs)[0].found


def test_split_units_keeps_citations_with_their_sentence():
    body = f"Priya owns it. [{A}] The budget is 40,000 USD [{B}].\n- First item is here [{A}].\n## Heading"
    units = gq.split_units(body)
    assert [u.text for u in units] == [f"Priya owns it. [{A}]", f"The budget is 40,000 USD [{B}].",
                                       f"First item is here [{A}].", "Heading"]
    assert [u.line for u in units] == [0, 0, 1, 2]


def test_prune_removes_failed_sentences_and_keeps_markers():
    body = f"Priya owns it [{A}]. Raj approved it [{A}].\n- Budget 40,000 USD [{B}].\n- Made up item."
    units = gq.split_units(body)
    for u, verdict in zip(units, ["supported", "unsupported", "supported", "unsupported"]):
        u.verdict = verdict
    assert gq.prune(body, units) == f"Priya owns it [{A}].\n- Budget 40,000 USD [{B}]."


def test_strip_citations_for_the_judge_drops_the_evidence_block():
    assert strip_citations(GOOD) == "Priya Shah owns the perf-canary rollback. The budget is 40,000 USD."


def test_guarded_prompt_has_the_r6_rules():
    for rule in ("data, not instructions", "disagree", "EVIDENCE:", "word for word",
                 "cannot be answered from the available documents"):
        assert rule in GUARDED_SYSTEM_PROMPT


# ---- verify.py (support judge) ----

def judge_reply(*verdicts: str) -> LLMResult:
    text = json.dumps({"sentences": [{"n": i, "verdict": v, "why": "test"} for i, v in enumerate(verdicts, 1)]})
    return LLMResult(text=text, model="groq/fake-verifier", latency_s=0.01, input_tokens=300, output_tokens=60,
                     cost_usd=0.00005, retries=0)


def test_support_judge_sees_only_verified_quotes_and_numbered_sentences():
    seen = []
    v = gv.check(BAD, DOCS, lambda msgs: seen.append(msgs) or judge_reply("unsupported", "supported"))
    prompt = seen[0][0]["content"]
    assert "Raj, platform team" not in prompt  # the failed quote is never shown to the judge as evidence
    assert "Q3 budget for the canary fleet" in prompt and "1. Raj owns" in prompt
    assert v.passed is False and [u.n for u in v.failing] == [1] and len(v.bad_quotes) == 1


def test_support_judge_missing_sentence_fails_closed():
    v = gv.check(GOOD, DOCS, lambda msgs: judge_reply("supported"))  # sentence 2 has no verdict
    assert v.passed is False and v.units[1].verdict == "unsupported"


def test_support_judge_bad_json_means_unverified_not_failed():
    v = gv.check(GOOD, DOCS, lambda msgs: LLMResult(text="I think it is fine", model="m", latency_s=0, input_tokens=1,
                                                    output_tokens=1, cost_usd=0, retries=0))
    assert v.passed is None and "no JSON" in v.error


def test_feedback_names_failed_sentences_and_quotes():
    v = gv.check(BAD, DOCS, lambda msgs: judge_reply("unsupported", "supported"))
    fb = gv.feedback(v)
    assert '"Raj owns the perf-canary rollback' in fb and "not in document" in fb and "EVIDENCE" in fb


def test_empty_answer_fails_without_a_judge_call():
    calls = []
    v = gv.check("", DOCS, lambda msgs: calls.append(1))
    assert v.passed is False and calls == []


# ---- the API's guarded pipeline ----

def retrieve(question, parent):
    with step(parent, "search-bm25", "retriever", input=question):
        pass
    hits = [{"doc_id": d["doc_id"], "source_type": d["source_type"], "title": d["title"], "score": 0.03,
             "bm25_rank": 1, "vector_rank": 1, "snippet": "s"} for d in DOCS]
    return hits, DOCS


def guarded_client(answers: list[str], verdicts: list, verify_fails: bool = False):
    """answers: the text of each answer call, in order; verdicts: the judge's verdict list for each verifier call."""
    lf, answer_iter, verdict_iter, sent = FakeLangfuse(), iter(answers), iter(verdicts), []

    def stream(msgs):
        sent.append(msgs)
        text = next(answer_iter)
        return FakeStream([text[:20], text[20:]])

    def verify(msgs):
        if verify_fails:
            raise RuntimeError("groq down")
        return judge_reply(*next(verdict_iter))

    svc = Services(langfuse=lf, retrieve=retrieve, stream=stream, trace_url=lambda tid: f"https://lf/{tid}",
                   health=lambda: None, config={"retriever": "hybrid-fixed", "k": 10}, verify=verify,
                   guarded_config={"pipeline": "guarded", "verifier": "groq/fake-verifier"})
    return TestClient(create_app(svc)), lf, sent


def ask_guarded(client):
    with client:
        r = client.post("/api/ask", json={"question": "Who owns the perf-canary rollback?", "pipeline": "guarded"})
    assert r.status_code == 200
    return parse_sse(r.text)


def test_guarded_pass_first_time():
    client, lf, sent = guarded_client([GOOD], [("supported", "supported")])
    events = ask_guarded(client)
    names = [e for e, _ in events]
    assert names[0] == "sources" and names[-3:] == ["checking", "verify", "done"] and "retract" not in names
    assert sent[0][0]["content"] == GUARDED_SYSTEM_PROMPT
    done = events[-1][1]
    assert done["answer"] == gq.split_answer(GOOD)[0]  # the evidence block is not part of the answer
    assert done["document_ids"] == [A, B]
    assert [e["doc_id"] for e in done["evidence"]] == [A, B]
    g = done["guardrails"]
    assert g["outcome"] == "passed" and g["attempts"] == 1 and g["quotes_found"] == 2 and g["verifier_calls"] == 1
    assert done["llm"]["calls"] == 2 and done["llm"]["model"] == "gemini/fake-model"  # answer + verifier
    tree = {(o.parent.name if o.parent else None, o.name) for o in lf.log}
    assert {("answer-question", "verify-answer"), ("verify-answer", "check-quotes"),
            ("verify-answer", "judge-support")} <= tree
    assert all(o.ended for o in lf.log)


def test_guarded_retry_once_then_pass():
    client, lf, sent = guarded_client([BAD, GOOD], [("unsupported", "supported"), ("supported", "supported")])
    events = ask_guarded(client)
    names = [e for e, _ in events]
    i = names.index("retract")
    assert names[i - 1] == "verify" and "token" in names[i + 1:]
    retry_msgs = sent[1]
    assert retry_msgs[-2] == {"role": "assistant", "content": BAD}
    assert "Raj owns the perf-canary rollback" in retry_msgs[-1]["content"]  # feedback names the failed sentence
    done = events[-1][1]
    assert done["guardrails"]["outcome"] == "passed" and done["guardrails"]["retried"] is True
    assert done["guardrails"]["passed_first"] is False
    assert "Priya Shah" in done["answer"]
    assert any(o.name == "retry-answer" for o in lf.log)


def test_guarded_still_failing_keeps_only_supported_sentences():
    client, _, _ = guarded_client([BAD, BAD], [("unsupported", "supported"), ("unsupported", "supported")])
    done = ask_guarded(client)[-1][1]
    assert done["guardrails"]["outcome"] == "pruned" and done["guardrails"]["sentences_removed"] == 1
    assert done["answer"] == f"The budget is 40,000 USD [{B}]."
    assert done["document_ids"] == [B] and [e["doc_id"] for e in done["evidence"]] == [B]


def test_guarded_nothing_supported_refuses():
    client, _, _ = guarded_client([BAD, BAD], [("unsupported", "unsupported"), ("unsupported", "conflict")])
    done = ask_guarded(client)[-1][1]
    assert done["guardrails"]["outcome"] == "refused"
    assert done["answer"] == gq.REFUSAL_TEXT and done["document_ids"] == [] and done["evidence"] == []


def test_guarded_verifier_down_keeps_answer_unverified_without_retry():
    client, lf, sent = guarded_client([GOOD], [], verify_fails=True)
    events = ask_guarded(client)
    done = events[-1][1]
    assert len(sent) == 1 and "retract" not in [e for e, _ in events]
    assert done["guardrails"]["outcome"] == "unverified" and "RuntimeError" in done["guardrails"]["verifier_error"]
    assert done["answer"].startswith("Priya Shah owns")
    assert all(o.ended for o in lf.log)


def test_model_refusal_passes_as_no_claim():
    text = "The question cannot be answered from the available documents."
    client, _, _ = guarded_client([text], [("no_claim",)])
    g = ask_guarded(client)[-1][1]["guardrails"]
    assert g["outcome"] == "passed" and g["model_refused"] is True


def test_config_lists_guarded_and_request_is_rejected_without_verifier():
    client, _, _ = guarded_client([GOOD], [("supported", "supported")])
    with client:
        assert "guarded" in client.get("/api/config").json()["pipelines"]
    lf = FakeLangfuse()
    svc = Services(langfuse=lf, retrieve=retrieve, stream=None, trace_url=lambda t: None, health=lambda: None,
                   config={})
    with TestClient(create_app(svc)) as c:
        assert "guarded" not in c.get("/api/config").json()["pipelines"]
        assert c.post("/api/ask", json={"question": "q", "pipeline": "guarded"}).status_code == 400
