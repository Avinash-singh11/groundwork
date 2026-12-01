"""R5 agent tests: the real MCP server and client (connected in-process, no network), the real LangGraph graph,
a fake search backend and a scripted fake model. No database, no model quota.
Run: python -I -m pytest backend/tests -q
"""
import json
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import anyio
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/, so `groundwork` imports under python -I
from groundwork.agent import graph  # noqa: E402
from groundwork.agent.toolclient import ToolClient, ToolError  # noqa: E402
from groundwork.api.main import Services, create_app, drive_in_thread  # noqa: E402
from groundwork.llm.gateway import LLMResult  # noqa: E402
from groundwork.tools.server import SEARCH_TOOLS, build_server  # noqa: E402

from test_api import FakeLangfuse, parse_sse  # noqa: E402

SOURCES = ["slack", "gmail", "linear", "jira", "github", "google_drive", "confluence", "hubspot", "fireflies"]


def doc_id(n: int) -> str:
    return f"dsid_{n:032x}"


class FakeBackend:
    """Ten documents per source; a search returns the ones whose source passes the filter, in a fixed order that
    depends on the query (so different queries give different rankings)."""

    def __init__(self, fail_sources: set[str] = frozenset(), fail_all: bool = False) -> None:
        self.calls: list[tuple[str, list[str] | None, int]] = []
        self.fail_sources, self.fail_all = fail_sources, fail_all
        self.docs = [{"doc_id": doc_id(i), "source_type": SOURCES[i % len(SOURCES)], "title": f"Doc {i}",
                      "content": f"Full text of doc {i}."} for i in range(90)]

    def search(self, query, sources, k):
        self.calls.append((query, sources, k))
        if (sources and set(sources) & self.fail_sources) or (self.fail_all and not sources):
            raise RuntimeError("database unavailable")
        pool = [d for d in self.docs if not sources or d["source_type"] in sources]
        shift = len(query) % len(pool)
        ranked = pool[shift:] + pool[:shift]
        return [{"doc_id": d["doc_id"], "source_type": d["source_type"], "title": d["title"], "score": 1 / (i + 1),
                 "bm25_rank": i + 1, "vector_rank": None, "snippet": f"snippet of {d['title']}"}
                for i, d in enumerate(ranked[:k])]

    def get_document(self, doc_id_):
        return [{k: d[k] for k in ("doc_id", "source_type", "title", "content")} for d in self.docs
                if d["doc_id"] == doc_id_]


def planner_reply(*calls: tuple[str, str], text: str = "") -> LLMResult:
    tool_calls = [{"id": f"call_{i}", "name": name, "arguments": {"query": q}} for i, (name, q) in enumerate(calls)]
    msg = {"role": "assistant", "content": text or None,
           "tool_calls": [{"id": c["id"], "type": "function",
                           "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])},
                           "provider_specific_fields": {"thought_signature": "sig"}} for c in tool_calls]}
    return LLMResult(text=text, model="gemini/fake", latency_s=0.01, input_tokens=50, output_tokens=10,
                     cost_usd=0.00001, retries=0, tool_calls=tool_calls, assistant_message=msg if calls else None)


class FakeModel:
    """Replays scripted replies for complete() (rewrite + planner) and records every request."""

    def __init__(self, replies: list) -> None:
        self.replies, self.requests = list(replies), []

    def __call__(self, role, messages, **kwargs):
        self.requests.append({"role": role, "messages": [dict(m) for m in messages], "kwargs": kwargs})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class FakeStream:
    def __init__(self, pieces, on_piece=None):
        self.pieces, self.on_piece = pieces, on_piece
        self.model_id = "gemini/fake-model"
        self.result, self.ttft_s, self.first_token_at = None, None, None
        self.read = 0

    def __iter__(self):
        self.ttft_s, self.first_token_at = 0.01, datetime.now(timezone.utc)
        for p in self.pieces:
            self.read += 1
            if self.on_piece:
                self.on_piece(self.read)
            yield p
        text = "".join(self.pieces)
        self.result = LLMResult(text=text, model=self.model_id, latency_s=0.02, input_tokens=1000,
                                output_tokens=len(self.pieces), cost_usd=0.0001, retries=0)


def run_agent(replies, history=None, backend=None, pieces=None, budget=graph.Budget(), on_piece=None,
              cancel=None):
    backend = backend or FakeBackend()
    model = FakeModel(replies)
    streams: list[FakeStream] = []
    lf = FakeLangfuse()
    root = lf.start_observation(name="answer-question")

    def stream(msgs):
        streams.append(FakeStream(pieces or ["Answer ", f"[{doc_id(0)}]."], on_piece))
        streams[-1].messages = msgs
        return streams[-1]

    events = []
    with ToolClient(build_server(backend)) as tools:
        ctx = graph.AgentContext(tools=tools, parent=root, complete=model, stream=stream, budget=budget,
                                 cancel=cancel or threading.Event())
        for kind, value in graph.run(ctx, "Who owns the perf-canary rollback?", history):
            events.append((kind, value))
            if on_piece is None and cancel is not None and kind == "token":
                cancel.set()
    root.end()
    return events, model, backend, streams, lf


# --- the MCP server ---

def test_verify_quote_tool_checks_word_for_word():
    """R6: the guardrails' quote check as an MCP tool."""
    backend = FakeBackend()
    backend.docs[3]["content"] = "Rollback owner for perf-canary: Priya Shah, platform team."
    with ToolClient(build_server(backend)) as tools:
        ok = tools.call("verify_quote", {"doc_id": doc_id(3), "quote": "rollback owner for PERF canary: Priya  Shah"})
        wrong = tools.call("verify_quote", {"doc_id": doc_id(3), "quote": "rollback owner for perf-canary: Raj Shah"})
        short = tools.call("verify_quote", {"doc_id": doc_id(3), "quote": "Priya Shah"})
        missing = tools.call("verify_quote", {"doc_id": "dsid_" + "f" * 32, "quote": "any five words at all"})
    assert ok == {"doc_id": doc_id(3), "found": True, "reason": None}
    assert wrong["found"] is False and wrong["reason"] == "not in document"
    assert short["found"] is False and short["reason"].startswith("too short")
    assert missing == {"doc_id": "dsid_" + "f" * 32, "found": False, "reason": "no document with this id"}


def test_server_lists_search_tools_with_schemas_and_filters_by_source():
    backend = FakeBackend()
    with ToolClient(build_server(backend)) as tools:
        listed = {t["name"]: t for t in tools.list_tools()}
        assert set(listed) == set(SEARCH_TOOLS) | {"get_document", "verify_quote"}
        assert listed["search_tickets"]["input_schema"]["required"] == ["query"]
        res = tools.call("search_tickets", {"query": "rollback", "k": 5})
    assert backend.calls == [("rollback", ["linear", "jira", "github"], 5)]
    assert len(res["documents"]) == 5
    assert {d["source_type"] for d in res["documents"]} <= {"linear", "jira", "github"}


def test_server_rejects_bad_arguments_as_tool_errors():
    with ToolClient(build_server(FakeBackend())) as tools:
        with pytest.raises(ToolError):
            tools.call("get_document", {"doc_id": "not-an-id"})
        with pytest.raises(ToolError):
            tools.call("search_all", {"query": "x", "k": 500})  # above the server's maximum
        assert tools.call("get_document", {"doc_id": doc_id(3)})["documents"][0]["title"] == "Doc 3"


def test_server_over_streamable_http():
    """The production transport: a real HTTP server on localhost, the client connecting by URL."""
    import socket

    import uvicorn

    from groundwork.tools.server import http_app

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(http_app(build_server(FakeBackend())), host="127.0.0.1", port=port,
                                        log_level="warning"))
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if srv.started:
                break
            time.sleep(0.05)
        with ToolClient(f"http://127.0.0.1:{port}/mcp") as tools:
            assert "search_all" in {t["name"] for t in tools.list_tools()}
            results = tools.call_many([("search_chat", {"query": "a"}), ("search_email", {"query": "b"})])
        assert [r["sources"] for r in results] == [["slack"], ["gmail"]]
    finally:
        srv.should_exit = True
        thread.join(timeout=5)


def test_function_schema_keeps_only_portable_keys():
    with ToolClient(build_server(FakeBackend())) as tools:
        schema = graph.to_function_schema(next(t for t in tools.list_tools() if t["name"] == "search_chat"))
    params = schema["function"]["parameters"]
    assert params["required"] == ["query"]
    assert params["properties"]["k"] == {"type": "integer", "description": "How many documents to return.",
                                         "minimum": 1, "maximum": 20}
    assert "title" not in json.dumps(params)


# --- the agent graph ---

def test_two_rounds_then_done():
    events, model, backend, streams, lf = run_agent([
        planner_reply(("search_tickets", "perf-canary rollback owner")),
        planner_reply(text="DONE"),
    ])
    kinds = [k for k, _ in events]
    assert kinds[0] == "sources" and kinds[-1] == "final" and kinds[1:-1] == ["token", "token"]
    final = events[-1][1]
    # the anchor (search_all of the question as asked, no LLM call) always runs first
    assert [s["tool"] for s in final["searches"]] == ["search_all", "search_tickets"]
    assert final["searches"][0]["anchor"] and backend.calls[0] == ("Who owns the perf-canary rollback?", None, 10)
    assert final["llm_calls"] == 3 and final["rounds"] == 2 and final["stop_reason"] == "planner-done"
    # the fake answer cites doc 0; it counts only if doc 0 was among the documents given to the model
    given = [h["doc_id"] for h in final["hits"]]
    assert final["document_ids"] == ([doc_id(0)] if doc_id(0) in given else [])
    assert len(final["hits"]) == graph.K and len(final["docs"]) == graph.K
    # round 2 saw the model's own message (with its thought signature) and one tool result per call, in order
    round2 = model.requests[1]["messages"]
    assert round2[2]["tool_calls"][0]["provider_specific_fields"] == {"thought_signature": "sig"}
    assert [m["tool_call_id"] for m in round2[3:]] == ["call_0"]
    assert all(m["role"] == "tool" and "snippet of" in m["content"] for m in round2[3:])
    # the planner was offered only the search tools, never get_document
    offered = [t["function"]["name"] for t in model.requests[0]["kwargs"]["tools"]]
    assert sorted(offered) == sorted(SEARCH_TOOLS)
    # the answer model read the fused documents' full text
    assert "Full text of doc" in streams[0].messages[1]["content"]


def test_sources_are_anchored_fusion_of_the_searches():
    events, *_ = run_agent([planner_reply(("search_all", "a"), ("search_all", "bb"))])
    final = events[-1][1]
    backend = FakeBackend()
    lists = [[d["doc_id"] for d in backend.search(q, None, 10)]
             for q in ("Who owns the perf-canary rollback?", "a", "bb")]
    hits = [h["doc_id"] for h in final["hits"]]
    assert hits == [i for i, _ in graph.anchored_fusion(lists[0], lists)]
    assert hits[:graph.ANCHOR_KEEP] == lists[0][:graph.ANCHOR_KEEP]  # the anchor's top 5 are never pushed out
    assert all(h["snippet"] for h in final["hits"])


def test_anchored_fusion_keeps_the_anchor_top_and_fills_by_rrf():
    anchor = [f"a{i}" for i in range(10)]
    other = [f"x{i}" for i in range(10)]  # two other searches agree on x*, so plain RRF would rank x* above a5-a9
    fused = graph.anchored_fusion(anchor, [anchor, other, other], k=10, keep=5)
    ids = [i for i, _ in fused]
    assert ids[:5] == anchor[:5] and len(ids) == 10 and len(set(ids)) == 10
    assert ids[5:] == other[:5]  # the free places go to the best RRF documents not already chosen
    assert [i for i, _ in graph.anchored_fusion([], [other])] == other  # no anchor: plain RRF


def test_clean_query_removes_invented_quoted_names_and_operators():
    seen = "Question: security review meeting for a financial services customer\n1. [fireflies] Cascade Financial: ..."
    q = '"Northbridge Capital Markets" OR "Cascade Financial" audit log retention'
    assert graph.clean_query(q, seen) == "Cascade Financial audit log retention"
    assert graph.clean_query('"Pocket Fathom Labs" OR "Contoso"', seen) == ""  # nothing usable left
    assert graph.clean_query("audit log retention AND backups", seen) == "audit log retention backups"
    assert graph.clean_query("rollback order of operations", seen) == "rollback order of operations"


def test_invented_names_are_cleaned_before_searching():
    events, model, backend, *_ = run_agent([
        planner_reply(("search_meetings", '"Northbridge Capital" OR perf-canary rollback'),
                      ("search_docs", '"Contoso Labs"')),
        planner_reply(text="DONE")])
    final = events[-1][1]
    assert [c[0] for c in backend.calls[1:]] == ["perf-canary rollback"]  # the all-invented query was dropped
    assert "queries-cleaned-round-1-2" in final["notes"]


def test_planner_sees_the_anchor_results():
    events, model, *_ = run_agent([planner_reply(text="DONE")])
    first = model.requests[0]["messages"][1]["content"]
    assert "Who owns the perf-canary rollback?" in first and "snippet of Doc" in first
    final = events[-1][1]
    # DONE in round 1 = the anchor results are enough: no further search, no fallback
    assert len(final["searches"]) == 1 and final["stop_reason"] == "planner-done"
    assert len(final["hits"]) == graph.K and final["llm_calls"] == 2


def test_search_budget_caps_calls_and_answers_every_call():
    events, model, backend, *_ = run_agent([
        planner_reply(*[("search_all", f"query {i}") for i in range(5)]),
    ])
    final = events[-1][1]
    assert len(backend.calls) == 3 and len(final["searches"]) == 3
    assert final["stop_reason"] == "search-budget" and final["llm_calls"] == 2  # planner + answer, no round 2
    tool_msgs = [m for m in final["messages"] if m["role"] == "tool"]
    assert len(tool_msgs) == 5 and tool_msgs[-1]["content"].startswith("Not run")


def test_llm_budget_skips_second_round():
    events, model, *_ = run_agent([planner_reply(("search_all", "x"))],
                                  budget=graph.Budget(max_llm_calls=2))
    final = events[-1][1]
    assert len(model.requests) == 1 and final["llm_calls"] == 2


def test_planner_failure_falls_back_to_the_r3_search():
    events, model, backend, *_ = run_agent([RuntimeError("provider down")])
    final = events[-1][1]
    assert backend.calls == [("Who owns the perf-canary rollback?", None, 10)]
    assert "planner-failed-round-1" in final["notes"] and final["answer"]


def test_planner_without_tool_call_falls_back_only_without_evidence():
    backend = FakeBackend(fail_all=True)  # the anchor (search_all) fails, so there is no evidence yet
    events, model, backend, *_ = run_agent([planner_reply(text="I think the answer is...")], backend=backend)
    final = events[-1][1]
    assert "anchor-failed" in final["notes"] and "planner-no-tool-call-fallback" in final["notes"]
    assert [c[1] for c in backend.calls] == [None, None]  # anchor, then the fallback R3 search
    assert len(model.requests) == 1


def test_failed_tool_call_keeps_the_other_results():
    backend = FakeBackend(fail_sources={"hubspot"})
    events, *_ = run_agent([planner_reply(("search_crm", "acme"), ("search_all", "acme renewal")),
                            planner_reply(text="DONE")], backend=backend)
    final = events[-1][1]
    crm = next(s for s in final["searches"] if s["tool"] == "search_crm")
    assert crm["error"] and crm["documents"] == 0
    assert len(final["hits"]) == graph.K  # the search_all results still feed the answer


def test_follow_up_is_rewritten_before_searching():
    history = [{"question": "Who owns the perf-canary rollback runbook?", "answer": "Priya's team owns it [x]."}]
    rewrite = LLMResult(text="When was the perf-canary rollback runbook last updated?", model="gemini/fake",
                        latency_s=0.01, input_tokens=40, output_tokens=12, cost_usd=0.00001, retries=0)
    events, model, backend, streams, _ = run_agent([rewrite, planner_reply(("search_docs", "runbook updated")),
                                                    planner_reply(text="DONE")], history=history)
    final = events[-1][1]
    assert "Priya's team owns it" in model.requests[0]["messages"][1]["content"]  # the rewrite saw the thread
    assert final["standalone"] == "When was the perf-canary rollback runbook last updated?"
    assert final["standalone"] in model.requests[1]["messages"][1]["content"]  # the planner got the rewrite
    assert final["standalone"] in streams[0].messages[1]["content"]  # and so did the answer prompt
    assert final["llm_calls"] == 4


def test_no_history_means_no_rewrite_call():
    events, model, *_ = run_agent([planner_reply(("search_all", "x")), planner_reply(text="DONE")])
    assert len(model.requests) == 2 and events[-1][1]["standalone"] == "Who owns the perf-canary rollback?"


def test_cancel_stops_reading_the_model_stream():
    cancel = threading.Event()
    events, _, _, streams, lf = run_agent([planner_reply(("search_all", "x")), planner_reply(text="DONE")],
                                          pieces=["a", "b", "c", "d", "e"], cancel=cancel,
                                          on_piece=lambda n: cancel.set() if n == 2 else None)
    final = events[-1][1]
    assert final.get("cancelled") and final["answer"] == "ab" and streams[0].read == 2


def test_every_step_is_traced_and_ended():
    events, model, backend, streams, lf = run_agent([planner_reply(("search_all", "x")), planner_reply(text="DONE")])
    names = [o.name for o in lf.log]
    for name in ("plan-searches", "call-mcp-tools", "read-documents", "generate-answer", "verify-answer"):
        assert name in names
    assert all(o.ended for o in lf.log)
    gen = next(o for o in lf.log if o.name == "generate-answer")
    assert gen.fields["usage_details"]["input"] == 1000 and gen.fields["cost_details"] == {"total": 0.0001}


# --- through the API ---

def agent_services(replies):
    lf = FakeLangfuse()
    backend, model = FakeBackend(), FakeModel(replies)

    def agent(question, history, parent, cancel):
        with ToolClient(build_server(backend)) as tools:
            ctx = graph.AgentContext(tools=tools, parent=parent, complete=model, cancel=cancel,
                                     stream=lambda msgs: FakeStream(["Owner is Doc 0 ", f"[{doc_id(0)}]."]))
            yield from graph.run(ctx, question, history)

    svc = Services(langfuse=lf, retrieve=None, stream=None, trace_url=lambda tid: f"https://lf.example/{tid}",
                   health=lambda: None, config={"retriever": "hybrid-fixed"}, agent=agent,
                   agent_config={"pipeline": "agent"})
    return svc, lf, model


def test_api_agent_pipeline_streams_the_same_contract():
    rewrite = LLMResult(text="Who owns perf-canary?", model="gemini/fake", latency_s=0.01, input_tokens=30,
                        output_tokens=5, cost_usd=0.00001, retries=0)
    svc, lf, model = agent_services([rewrite, planner_reply(("search_all", "perf-canary")),
                                     planner_reply(text="DONE")])
    with TestClient(create_app(svc)) as client:
        r = client.post("/api/ask", json={"question": "Who owns perf-canary?", "pipeline": "agent",
                                          "history": [{"question": "q1", "answer": "a1"}]})
    events = parse_sse(r.text)
    assert [e for e, _ in events][0] == "sources" and events[-1][0] == "done"
    done = events[-1][1]
    assert done["llm"]["calls"] == 4  # rewrite + 2 planning rounds + answer
    assert done["agent"]["searches"][0]["tool"] == "search_all"
    assert done["agent"]["stop_reason"] == "planner-done"
    assert set(done["timings"]) == {"retrieve_ms", "ttft_ms", "total_ms"}
    root = next(o for o in lf.log if o.parent is None)
    assert root.fields["input"] == "Who owns perf-canary?"  # trace input = the question only
    assert "User: q1\nAssistant: a1" in model.requests[0]["messages"][1]["content"]  # history reached Route
    assert all(o.ended for o in lf.log)


def test_api_agent_requested_but_not_enabled_is_400():
    from test_api import make_services
    svc, lf = make_services()
    with TestClient(create_app(svc)) as client:
        r = client.post("/api/ask", json={"question": "q", "pipeline": "agent"})
    assert r.status_code == 400 and lf.log == []


def test_api_rejects_too_long_history():
    svc, lf, _ = agent_services([])
    with TestClient(create_app(svc)) as client:
        r = client.post("/api/ask", json={"question": "q", "history": [{"question": "q", "answer": "a"}] * 11})
    assert r.status_code == 422


def test_drive_in_thread_close_does_not_block_the_event_loop():
    """Closing a generator whose close is slow (like the agent waiting for a running step) runs off the loop."""
    def slow_close():
        try:
            while True:
                yield 1
        finally:
            time.sleep(0.5)

    ticks = []

    async def main():
        async def ticker():
            for _ in range(10):
                ticks.append(time.perf_counter())
                await anyio.sleep(0.05)

        async with anyio.create_task_group() as tg:
            tg.start_soon(ticker)
            with anyio.move_on_after(0.05):
                async for _ in drive_in_thread(slow_close()):
                    await anyio.sleep(0.01)

    anyio.run(main)
    gaps = [b - a for a, b in zip(ticks, ticks[1:])]
    assert max(gaps) < 0.3  # the ticker kept running while close() slept for 0.5 s
