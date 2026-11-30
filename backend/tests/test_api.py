"""API tests with fake search and a fake model: no database, no model quota, no network.

They check the SSE contract the UI will rely on (event order and fields), input validation, error handling,
and that each request makes one trace with the expected steps, all ended.
Run: python -I -m pytest backend/tests -q
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import anyio
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/, so `groundwork` imports under python -I
from groundwork.api.main import Services, answer_events, create_app, drive_in_thread  # noqa: E402
from groundwork.llm.gateway import LLMResult  # noqa: E402
from groundwork.observability.tracing import step  # noqa: E402

DOC_A = "dsid_" + "a" * 32
DOC_B = "dsid_" + "b" * 32
NOT_GIVEN = "dsid_" + "c" * 32  # an id the model was not given: must not count as a citation


class FakeObs:
    """Records what the API does with Langfuse observations."""

    def __init__(self, log: list, name: str, as_type: str, parent: "FakeObs | None" = None, **fields) -> None:
        self.log, self.name, self.as_type, self.parent = log, name, as_type, parent
        self.fields, self.ended, self.trace_id = dict(fields), False, "t" * 32
        log.append(self)

    def start_observation(self, *, name: str, as_type: str = "span", **fields) -> "FakeObs":
        return FakeObs(self.log, name, as_type, self, **fields)

    def update(self, **fields) -> "FakeObs":
        self.fields.update(fields)
        return self

    def end(self) -> None:
        self.ended = True

    def set_trace_as_public(self) -> "FakeObs":
        self.public = True
        return self


class FakeLangfuse:
    def __init__(self) -> None:
        self.log: list[FakeObs] = []

    def start_observation(self, *, name: str, as_type: str = "span", **fields) -> FakeObs:
        return FakeObs(self.log, name, as_type, None, **fields)


class FakeStream:
    def __init__(self, pieces: list[str], fail: bool = False) -> None:
        self.pieces, self.fail = pieces, fail
        self.model_id = "gemini/fake-model"
        self.result, self.ttft_s, self.first_token_at = None, None, None

    def __iter__(self):
        if self.fail:
            raise RuntimeError("provider down: secret-ish details the user must not see")
        self.ttft_s, self.first_token_at = 0.01, datetime.now(timezone.utc)
        yield from self.pieces
        text = "".join(self.pieces)
        self.result = LLMResult(text=text, model=self.model_id, latency_s=0.02, input_tokens=100,
                                output_tokens=len(self.pieces), cost_usd=0.0001, retries=0, cached_input_tokens=80)


def fake_retrieve(question, parent):
    with step(parent, "search-bm25", "retriever", input=question):
        pass
    hits = [{"doc_id": DOC_A, "source_type": "slack", "title": "A", "score": 0.03, "bm25_rank": 1, "vector_rank": 2,
             "snippet": "roll back perf-canary with the deploy tool"},
            {"doc_id": DOC_B, "source_type": "gmail", "title": "B", "score": 0.02, "bm25_rank": None, "vector_rank": 1,
             "snippet": "canary notes"}]
    docs = [{"doc_id": h["doc_id"], "source_type": h["source_type"], "title": h["title"], "content": "text"}
            for h in hits]
    return hits, docs


def make_services(pieces=None, fail=False, retrieve=fake_retrieve):
    lf = FakeLangfuse()
    pieces = pieces if pieces is not None else ["The rollback ", f"uses perf-canary [{DOC_A}] ", f"[{NOT_GIVEN}]."]
    svc = Services(langfuse=lf, retrieve=retrieve, stream=lambda msgs: FakeStream(pieces, fail),
                   trace_url=lambda tid: f"https://langfuse.example/traces/{tid}", health=lambda: None,
                   config={"retriever": "hybrid-fixed", "k": 10})
    return svc, lf


def make_client(pieces=None, fail=False, retrieve=fake_retrieve):
    svc, lf = make_services(pieces, fail, retrieve)
    return TestClient(create_app(svc)), lf


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = [ln for ln in block.splitlines() if ln and not ln.startswith(":")]  # ":" lines = keep-alive comments
        if not lines:
            continue
        event = next(ln[len("event: "):] for ln in lines if ln.startswith("event: "))
        data = json.loads("".join(ln[len("data: "):] for ln in lines if ln.startswith("data: ")))
        events.append((event, data))
    return events


def ask(client, question="How do we roll back perf-canary?"):
    with client:  # runs the app's startup and shutdown
        r = client.post("/api/ask", json={"question": question})
    return r


def test_event_order_and_fields():
    client, lf = make_client()
    r = ask(client)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    names = [e for e, _ in events]
    assert names[0] == "sources" and names[-1] == "done"
    assert names[1:-1] == ["token"] * 3
    assert [d["doc_id"] for d in events[0][1]["documents"]] == [DOC_A, DOC_B]
    assert all(d["snippet"] for d in events[0][1]["documents"])  # the UI's source cards show this quote
    assert "".join(d["text"] for e, d in events if e == "token").startswith("The rollback")
    done = events[-1][1]
    assert done["document_ids"] == [DOC_A]  # NOT_GIVEN was never retrieved, so it is dropped
    assert set(done["timings"]) == {"retrieve_ms", "ttft_ms", "total_ms"}
    assert done["timings"]["ttft_ms"] <= done["timings"]["total_ms"]
    assert done["llm"]["input_tokens"] == 100 and done["llm"]["cached_input_tokens"] == 80
    assert done["llm"]["cost_usd"] == 0.0001
    assert done["trace_url"].endswith("t" * 32)


def test_one_trace_with_all_steps_ended():
    client, lf = make_client()
    ask(client)
    roots = [o for o in lf.log if o.parent is None]
    assert len(roots) == 1 and roots[0].name == "answer-question"
    assert roots[0].fields["input"] == "How do we roll back perf-canary?"  # trace input = the question only
    assert getattr(roots[0], "public", False)  # the UI's trace link opens without a Langfuse login (Day 7)
    assert roots[0].fields["output"]["document_ids"] == [DOC_A]
    tree = {(o.parent.name if o.parent else None, o.name, o.as_type) for o in lf.log}
    assert ("answer-question", "retrieve-documents", "retriever") in tree
    assert ("retrieve-documents", "search-bm25", "retriever") in tree
    assert ("answer-question", "generate-answer", "generation") in tree
    gen = next(o for o in lf.log if o.name == "generate-answer")
    assert gen.fields["usage_details"] == {"input": 20, "input_cached_tokens": 80, "output": 3}  # no overlap
    assert gen.fields["completion_start_time"] is not None  # lets Langfuse show TTFT
    assert all(o.ended for o in lf.log)


def test_model_failure_sends_error_event_without_details():
    client, lf = make_client(fail=True)
    events = parse_sse(ask(client).text)
    assert [e for e, _ in events] == ["sources", "error"]
    assert events[-1][1]["message"] == "answer failed (RuntimeError)"
    assert "secret" not in json.dumps(events)
    root = next(o for o in lf.log if o.parent is None)
    assert root.fields["level"] == "ERROR" and all(o.ended for o in lf.log)


def test_retrieval_failure_sends_error_event():
    def broken(question, parent):
        raise ConnectionError("db gone")

    client, lf = make_client(retrieve=broken)
    events = parse_sse(ask(client).text)
    assert [e for e, _ in events] == ["error"]
    step_obs = next(o for o in lf.log if o.name == "retrieve-documents")
    assert step_obs.fields["level"] == "ERROR" and step_obs.ended


@pytest.mark.parametrize("question", ["", "   ", "x" * 2001])
def test_bad_question_is_rejected_before_streaming(question):
    client, lf = make_client()
    r = ask(client, question)
    assert r.status_code == 422
    assert lf.log == []  # no trace for a request that never ran


def test_health():
    client, _ = make_client()
    with client:
        assert client.get("/api/health").json() == {"status": "ok"}


def test_client_disconnect_mid_answer_ends_every_step():
    """Closing the event generator = what drive_in_thread does when the client goes away."""
    svc, lf = make_services()
    events = answer_events(svc, "How do we roll back perf-canary?")
    assert next(events).event == "sources"
    assert next(events).data == {"text": "The rollback "}
    events.close()
    root = next(o for o in lf.log if o.parent is None)
    gen = next(o for o in lf.log if o.name == "generate-answer")
    assert root.fields["level"] == "WARNING" and "disconnected" in root.fields["status_message"]
    assert gen.fields["level"] == "WARNING" and gen.fields["output"] == "The rollback "  # what the user saw
    assert all(o.ended for o in lf.log)


def test_drive_in_thread_closes_the_generator_when_cancelled():
    """A disconnect cancels the task reading the stream; the blocking generator must still be closed."""
    closed, seen = [], []

    def slow():
        try:
            for i in range(1000):
                time.sleep(0.01)
                yield i
        finally:
            closed.append(True)

    async def read_until_cancelled():
        with anyio.move_on_after(0.2):  # cancels the loop below, like FastAPI does on disconnect
            async for item in drive_in_thread(slow()):
                seen.append(item)

    anyio.run(read_until_cancelled)
    assert 0 < len(seen) < 1000 and closed == [True]


# --- Day 7: rate limits and CORS for the public link ---

def test_rate_limit_per_ip_returns_429_before_streaming():
    from groundwork.api.ratelimit import RateLimiter
    svc, lf = make_services()
    client = TestClient(create_app(svc, limiter=RateLimiter(per_ip_per_hour=2, per_day=0)))
    with client:
        bad = client.post("/api/ask", json={"question": "   "})  # invalid: must not use up the allowance
        codes = [client.post("/api/ask", json={"question": "q"}).status_code for _ in range(3)]
        last = client.post("/api/ask", json={"question": "q"})
    assert bad.status_code == 422
    assert codes == [200, 200, 429]
    assert last.status_code == 429 and int(last.headers["Retry-After"]) > 0
    assert "2 questions per hour" in last.json()["detail"]
    assert len([o for o in lf.log if o.parent is None]) == 2  # rejected requests make no trace and no model call


def test_cors_allows_only_listed_origins():
    svc, _ = make_services()
    client = TestClient(create_app(svc, cors_origins=["https://groundwork.example"]))
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    with client:
        ok = client.options("/api/ask", headers={"Origin": "https://groundwork.example", **preflight})
        other = client.options("/api/ask", headers={"Origin": "https://evil.example", **preflight})
        health = client.get("/api/health", headers={"Origin": "https://groundwork.example"})
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == "https://groundwork.example"
    assert other.status_code == 400 and "access-control-allow-origin" not in other.headers
    assert health.headers["access-control-allow-origin"] == "https://groundwork.example"
