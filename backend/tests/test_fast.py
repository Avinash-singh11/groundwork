"""Day 10-12 tests (no database, no Redis, no model calls): trace steps in `done`, the R8 answerer option,
the semantic cache, the router, the backup model and the R7 fast pipeline.
Run: python -I -m pytest backend/tests -q
"""
import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from groundwork.api.main import create_app  # noqa: E402
from groundwork.cache.semantic import SemanticCache, namespace  # noqa: E402
from groundwork.llm import gateway, router  # noqa: E402
from groundwork.llm.gateway import LLMResult  # noqa: E402
from groundwork.llm.router import Route  # noqa: E402
from groundwork.observability.tracing import step  # noqa: E402
from test_api import DOC_A, FakeStream, fake_retrieve, make_services, parse_sse  # noqa: E402

R8_MODEL = gateway.R8_ANSWERERS[1] if len(gateway.R8_ANSWERERS) > 1 else "gemini/other"


class FakeRedis:
    """The few Redis commands the cache uses, in memory."""

    def __init__(self) -> None:
        self.kv, self.h, self.z = {}, {}, {}
        self.fail = False

    def _check(self):
        if self.fail:
            raise ConnectionError("redis down")

    def get(self, k):
        self._check()
        return self.kv.get(k)

    def incr(self, k):
        self.kv[k] = int(self.kv.get(k, 0)) + 1

    def hset(self, k, f, v):
        self.h.setdefault(k, {})[f.encode() if isinstance(f, str) else f] = v.encode() if isinstance(v, str) else v

    def hget(self, k, f):
        return self.h.get(k, {}).get(f.encode() if isinstance(f, str) else f)

    def hgetall(self, k):
        self._check()
        return dict(self.h.get(k, {}))

    def hdel(self, k, *fs):
        for f in fs:
            self.h.get(k, {}).pop(f.encode() if isinstance(f, str) else f, None)

    def zadd(self, k, mapping):
        for m, sc in mapping.items():
            self.z.setdefault(k, {})[m.encode() if isinstance(m, str) else m] = sc

    def zcard(self, k):
        return len(self.z.get(k, {}))

    def zrange(self, k, a, b):
        return [m for m, _ in sorted(self.z.get(k, {}).items(), key=lambda x: x[1])][a:b + 1]

    def zrem(self, k, *ms):
        for m in ms:
            self.z.get(k, {}).pop(m.encode() if isinstance(m, str) else m, None)

    def expire(self, k, s):
        pass

    def pipeline(self):
        self._check()
        return self

    def execute(self):
        return []


def unit(seed: int, near: np.ndarray | None = None, noise: float = 0.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = rng.normal(size=384).astype(np.float32) if near is None else near + noise * rng.normal(size=384).astype(np.float32)
    return (v / np.linalg.norm(v)).astype(np.float32)


# ---------- trace steps (Day 10) ----------

def test_done_carries_steps_for_the_trace_panel():
    svc, lf = make_services()
    with TestClient(create_app(svc)) as client:
        events = parse_sse(client.post("/api/ask", json={"question": "How do we roll back?"}).text)
    steps = events[-1][1]["steps"]
    names = [s["name"] for s in steps]
    assert names == ["retrieve-documents", "search-bm25", "generate-answer"]
    assert [s["depth"] for s in steps] == [1, 2, 1]
    assert all(s["ms"] is not None and s["ms"] >= 0 and s["start_ms"] >= 0 for s in steps)
    gen = steps[-1]
    assert gen["model"] == "fake-model" and gen["tokens"] == 100 + 3 and gen["cost_usd"] == 0.0001


def test_error_event_carries_steps_without_provider_details():
    svc, lf = make_services(fail=True)
    with TestClient(create_app(svc)) as client:
        events = parse_sse(client.post("/api/ask", json={"question": "q"}).text)
    err = events[-1][1]
    gen = [s for s in err["steps"] if s["name"] == "generate-answer"][0]
    assert gen["level"] == "ERROR" and gen["status"] == "RuntimeError"


# ---------- R8: answerer option ----------

def r8_services():
    svc, lf = make_services()
    calls = []

    def stream_model(msgs, model, fallback):
        calls.append((model, fallback))
        s = FakeStream(["Answer ", f"[{DOC_A}]."])
        s.model_id = model
        return s

    svc.stream_model = stream_model
    return svc, calls


def test_r8_answerer_is_used_and_reported():
    svc, calls = r8_services()
    with TestClient(create_app(svc)) as client:
        events = parse_sse(client.post("/api/ask", json={"question": "q", "pipeline": "hybrid",
                                                         "answerer": R8_MODEL}).text)
    assert calls == [(R8_MODEL, False)]  # no backup model in a model comparison
    assert events[-1][1]["llm"]["model"] == R8_MODEL


@pytest.mark.parametrize("body", [{"answerer": "openai/not-offered"},
                                  {"answerer": gateway.R8_ANSWERERS[0], "pipeline": "guarded"}])
def test_r8_answerer_refused(body):
    svc, calls = r8_services()
    with TestClient(create_app(svc)) as client:
        r = client.post("/api/ask", json={"question": "q", **body})
    assert r.status_code == 400 and calls == []


# ---------- semantic cache ----------

def test_cache_hit_on_near_duplicate_miss_on_other_question():
    c = SemanticCache(FakeRedis(), threshold=0.95)
    q = unit(1)
    c.store("ns", "How do we roll back perf-canary?", q, {"answer": "A"})
    hit, sim = c.lookup("ns", unit(0, near=q, noise=0.01))
    assert hit is not None and hit.payload == {"answer": "A"} and sim > 0.95
    miss, sim2 = c.lookup("ns", unit(2))
    assert miss is None and sim2 < 0.95
    assert c.lookup("other-ns", q)[0] is None  # another commit/pipeline/model never sees this entry


def test_cache_reload_after_store_and_eviction():
    c = SemanticCache(FakeRedis(), threshold=0.95, max_entries=2)
    a, b, d = unit(1), unit(2), unit(3)
    c.store("ns", "a", a, {"n": 1})
    assert c.lookup("ns", a)[0] is not None
    c.store("ns", "b", b, {"n": 2})  # the local copy must notice the new version
    assert c.lookup("ns", b)[0].payload == {"n": 2}
    c.store("ns", "d", d, {"n": 3})  # past max_entries: the oldest ("a") goes
    assert c.lookup("ns", a)[0] is None and c.lookup("ns", d)[0] is not None


def test_namespace_has_commit_pipeline_model():
    assert namespace("abc123", "fast", "gemini/x") == "abc123:fast:gemini/x"


# ---------- router ----------

def fake_complete(text):
    def call(model, messages, **kw):
        return LLMResult(text=text, model="groq/openai/gpt-oss-20b", latency_s=0.1, input_tokens=300,
                         output_tokens=20, cost_usd=0.00003, retries=0)
    return call


def test_router_reads_path():
    r = router.route("What is the status of every customer pilot this quarter?",
                     fake_complete('{"path": "agent", "reason": "needs many documents"}'))
    assert r.path == "agent" and r.error is None


@pytest.mark.parametrize("call", [fake_complete("I think agent"), fake_complete('{"path": "maybe"}')])
def test_router_unreadable_reply_goes_fast(call):
    r = router.route("q", call)
    assert r.path == "fast" and r.error


def test_router_failure_goes_fast():
    def boom(*a, **k):
        raise RuntimeError("down")
    r = router.route("q", boom)
    assert r.path == "fast" and r.llm is None and "RuntimeError" in r.error


# ---------- backup model (gateway.Stream fallback) ----------

def test_stream_falls_back_once_before_any_text(monkeypatch):
    used = []

    class Chunk:
        def __init__(self, text):
            self.choices = [type("C", (), {"delta": type("D", (), {"content": text})()})()]

    def completion(model, **kw):
        used.append(model)
        if model == "gemini/main":
            raise gateway.litellm.ServiceUnavailableError("503 high demand", llm_provider="gemini", model=model)
        return iter([Chunk("ok")])

    def builder(chunks, messages):
        usage = type("U", (), {"prompt_tokens": 10, "completion_tokens": 1, "prompt_tokens_details": None})()
        msg = type("M", (), {"content": "ok"})()
        return type("R", (), {"choices": [type("C", (), {"message": msg})()], "usage": usage})()

    monkeypatch.setattr(gateway.litellm, "completion", completion)
    monkeypatch.setattr(gateway.litellm, "stream_chunk_builder", builder)
    monkeypatch.setattr(gateway.litellm, "completion_cost", lambda r: 0.0)
    monkeypatch.setattr(gateway.time, "sleep", lambda s: None)
    monkeypatch.setitem(gateway.FALLBACKS, "gemini/main", "gemini/backup")
    s = gateway.Stream("gemini/main", [{"role": "user", "content": "q"}], max_retries=1, fallback=True)
    assert "".join(s) == "ok"
    assert used == ["gemini/main", "gemini/main", "gemini/backup"]
    assert s.result.model == "gemini/backup" and s.result.fallback_from == "gemini/main"
    # without fallback=True the error reaches the caller
    used.clear()
    with pytest.raises(gateway.litellm.ServiceUnavailableError):
        "".join(gateway.Stream("gemini/main", [{"role": "user", "content": "q"}], max_retries=0))


# ---------- R7 fast pipeline ----------

def fast_services(path="fast", agent=False):
    svc, lf = make_services()
    qvecs = {"How do we roll back perf-canary?": unit(1), "How do we roll back the perf-canary?": unit(0, unit(1), 0.01),
             "Something else entirely": unit(7)}
    svc.embed = lambda q: qvecs.get(q, unit(9))
    svc.cache = SemanticCache(FakeRedis(), threshold=0.95)
    seen = {"routes": 0, "retrieve": []}

    def route(q):
        seen["routes"] += 1
        return Route(path, "test", LLMResult(text="{}", model="groq/openai/gpt-oss-20b", latency_s=0.1,
                                             input_tokens=300, output_tokens=20, cost_usd=0.00003, retries=0))

    def retrieve(question, parent, qvec=None, parallel=False):
        seen["retrieve"].append((qvec is not None, parallel))
        return fake_retrieve(question, parent)

    svc.route, svc.retrieve = route, retrieve
    svc.stream_model = lambda msgs, model, fallback: FakeStream(["Use the deploy tool ", f"[{DOC_A}]."])
    svc.fast_config = {"router": "groq/openai/gpt-oss-20b"}
    if agent:
        def fake_agent(question, history, parent, cancel):
            with step(parent, "plan-searches", "generation", model="planner"):
                pass
            hits, _ = fake_retrieve(question, parent)
            yield "sources", hits
            yield "token", f"Agent answer [{DOC_A}]."
            yield "final", {"answer": f"Agent answer [{DOC_A}].", "document_ids": [DOC_A], "searches": [],
                            "rounds": 1, "llm": [LLMResult(text="x", model="gemini/fake", latency_s=1, input_tokens=50,
                                                           output_tokens=5, cost_usd=0.001, retries=0)]}
        svc.agent = fake_agent
    return svc, seen


def ask_fast(client, q, history=None):
    return parse_sse(client.post("/api/ask", json={"question": q, "pipeline": "fast",
                                                   **({"history": history} if history else {})}).text)


def test_fast_miss_then_hit():
    svc, seen = fast_services()
    with TestClient(create_app(svc)) as client:
        first = ask_fast(client, "How do we roll back perf-canary?")
        second = ask_fast(client, "How do we roll back the perf-canary?")  # same meaning, other words
        third = ask_fast(client, "Something else entirely")
    d1, d2, d3 = first[-1][1], second[-1][1], third[-1][1]
    assert [e for e, _ in first][:1] == ["sources"] and d1["route"]["path"] == "fast"
    assert d1["cache"]["hit"] is False and d1["cache"]["stored"] is True
    assert seen["retrieve"][0] == (True, True)  # vector reused, BM25 in parallel
    assert d1["llm"]["calls"] == 2  # answer + router
    assert [e for e, _ in second] == ["sources", "token", "done"]
    assert d2["cache"]["hit"] is True and d2["cache"]["similarity"] >= 0.95 and d2["llm"]["calls"] == 0
    assert d2["document_ids"] == d1["document_ids"] and second[1][1]["text"].startswith("Use the deploy tool")
    assert [s["name"] for s in d2["steps"]] == ["embed-query", "cache-lookup"]
    assert d3["cache"]["hit"] is False and seen["routes"] == 2  # the hit skipped the router


def test_fast_follow_up_skips_cache():
    svc, seen = fast_services()
    with TestClient(create_app(svc)) as client:
        ask_fast(client, "How do we roll back perf-canary?")
        ev = ask_fast(client, "How do we roll back perf-canary?",
                      history=[{"question": "earlier", "answer": "earlier answer"}])
    assert ev[-1][1]["cache"] == {"enabled": False, "hit": False}


def test_fast_cache_outage_still_answers():
    svc, seen = fast_services()
    svc.cache.r.fail = True
    with TestClient(create_app(svc)) as client:
        ev = ask_fast(client, "How do we roll back perf-canary?")
    d = ev[-1][1]
    assert [e for e, _ in ev][-1] == "done" and d["cache"]["error"] == "ConnectionError"


def test_fast_agent_route():
    svc, seen = fast_services(path="agent", agent=True)
    with TestClient(create_app(svc)) as client:
        ev = ask_fast(client, "Give me the status of every pilot")
        again = ask_fast(client, "Give me the status of every pilot")
    d = ev[-1][1]
    assert d["route"]["path"] == "agent" and d["document_ids"] == [DOC_A]
    assert d["llm"]["calls"] == 2  # the agent's one call + the router
    assert "plan-searches" in [s["name"] for s in d["steps"]]
    assert again[-1][1]["cache"]["hit"] is True and again[-1][1]["cache"]["original_path"] == "agent"


def test_fast_agent_route_without_agent_goes_fast():
    svc, seen = fast_services(path="agent", agent=False)
    with TestClient(create_app(svc)) as client:
        ev = ask_fast(client, "Give me the status of every pilot")
    assert ev[-1][1]["route"]["path"] == "fast"


def test_fast_router_off_takes_fast_path_with_cache():
    svc, seen = fast_services(path="agent", agent=True)  # the agent exists but must never be used
    svc.route = None  # FAST_ROUTER=off
    svc.fast_config = {"router": None}
    with TestClient(create_app(svc)) as client:
        first = ask_fast(client, "How do we roll back perf-canary?")
        second = ask_fast(client, "How do we roll back the perf-canary?")
    d1, d2 = first[-1][1], second[-1][1]
    assert d1["route"]["path"] == "fast" and d1["route"]["model"] is None and d1["route"]["cost_usd"] == 0.0
    assert d1["llm"]["calls"] == 1  # the answer only, no router call
    assert "route-question" not in [s["name"] for s in d1["steps"]]
    assert seen["routes"] == 0 and seen["retrieve"][0] == (True, True)
    assert d1["cache"]["stored"] is True and d2["cache"]["hit"] is True


def test_fast_router_env(monkeypatch):
    from groundwork.api import main

    for value, on in (("", True), ("on", True), ("OFF", False)):
        monkeypatch.setenv("FAST_ROUTER", value)
        assert main.fast_router_from_env() is on
    monkeypatch.setenv("FAST_ROUTER", "maybe")
    with pytest.raises(SystemExit):
        main.fast_router_from_env()


def test_fast_slow_router_takes_fast_path(monkeypatch):
    import time as _time

    from groundwork.api import main

    monkeypatch.setattr(main, "ROUTER_DEADLINE_S", 0.2)
    svc, seen = fast_services(path="agent", agent=True)
    slow_route = svc.route

    def route(q):
        _time.sleep(1.0)
        return slow_route(q)

    svc.route = route
    with TestClient(create_app(svc)) as client:
        ev = ask_fast(client, "Give me the status of every pilot")
    d = ev[-1][1]
    assert d["route"]["path"] == "fast" and d["route"]["error"] == "timeout"
    assert d["timings"]["total_ms"] < 900  # did not wait for the slow router


def test_list_price_falls_back_to_our_model_id(monkeypatch):
    def not_mapped(resp):
        raise Exception("This model isn't mapped yet. model=openai/gpt-oss-20b")

    monkeypatch.setattr(gateway.litellm, "completion_cost", not_mapped)
    monkeypatch.setitem(gateway.litellm.model_cost, "groq/test-model",
                        {"input_cost_per_token": 1e-6, "output_cost_per_token": 2e-6})
    usage = type("U", (), {"prompt_tokens": 1000, "completion_tokens": 100, "prompt_tokens_details": None})()
    resp = type("R", (), {"usage": usage})()
    assert gateway.list_price(resp, "groq/test-model") == pytest.approx(1000 * 1e-6 + 100 * 2e-6)
    assert gateway.list_price(resp, "groq/unknown") is None


def test_cache_needs_the_same_numbers():
    c = SemanticCache(FakeRedis(), threshold=0.92)
    q = unit(1)
    c.store("ns", "What was the API uptime in Q2 2026?", q, {"answer": "99.95%"})
    near = unit(0, near=q, noise=0.01)
    assert c.lookup("ns", near, "What was the uptime of the API in Q2 2026?")[0] is not None
    assert c.lookup("ns", near, "What was the API uptime in Q3 2026?")[0] is None
