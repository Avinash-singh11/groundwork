"""The R5 agent: a LangGraph state graph that plans its own searches through the MCP tools, within a budget.

    route -> anchor -> plan -> retrieve -+-> plan (second round, if budget left and the planner wants more)
                                         +-> read -> draft -> verify -> end
    (plan -> read directly when the planner calls no tool)

  route     follow-up memory: with earlier turns in the thread, rewrite the new question into a standalone one
            ("and who owns it?" -> "who owns the perf-canary rollback runbook?"). No history = no LLM call.
  anchor    R5b: search_all on the (standalone) question as asked = exactly the R3 search, no LLM call. The agent
            starts from the baseline's evidence and can only add to it.
  plan      the planner model sees the question, the anchor results and the MCP search tools (names + descriptions
            + argument schemas, fetched from the server with list_tools) and either replies DONE or calls up to the
            searches left in the budget, only for what the results do not cover yet. Round 2: same, with the new
            results. Queries are cleaned in code: quoted phrases that appear nowhere in the question or the results
            seen so far (invented names) and OR/AND operators are removed.
  retrieve  runs the chosen tool calls on the MCP server, in parallel.
  read      anchored fusion (R5b): the anchor's top 5 documents always stay; the other 5 places go to the best
            remaining documents by RRF (rrf k 60) over every search. Reads their full text with get_document and
            sends the `sources` event.
  draft     the unchanged R0/R3 answer prompt over those 10 documents, streamed token by token.
  verify    pass-through: the R6 guardrails (groundwork/guardrails) are measured on the R3 hybrid search as the API's
            "guarded" pipeline, because R5 measured below R3 (decision 2026-12-02); the agent keeps its R5 shape.

Budget (per question; Budget below): at most 3 searches (the anchor counts), 4 LLM calls (rewrite + planning
rounds + draft) and 2 planning rounds; after 30 s no new planning round starts (the answer is still written). A step
never fails the question: a failed planner call keeps the anchor results (or, if the anchor failed too, runs
search_all(question), the R3 search); a failed tool call is skipped.
Every step is a child observation of the request's Langfuse trace.
"""
from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from groundwork.llm import gateway
from groundwork.llm.answer import SYSTEM_PROMPT, build_messages, cited_ids
from groundwork.llm.gateway import LLMResult
from groundwork.observability.tracing import step
from groundwork.retrieval.hybrid import RRF_K, rrf

K = 10  # documents given to the answer model, as in R0-R3
PLANNER = "planner"  # role in configs/models.yaml
ANSWERER = "answerer"
FALLBACK_TOOL = "search_all"
ANCHOR_TOOL = "search_all"
ANCHOR_KEEP = 5  # R5b: the anchor's top 5 always stay in the final K; the planner's searches compete for the rest
HISTORY_TURNS = 3  # earlier turns the rewrite step sees
HISTORY_ANSWER_CHARS = 1500  # of each earlier answer: enough to resolve "it" / "that project"


@dataclass(frozen=True)
class Budget:
    max_searches: int = 3
    max_llm_calls: int = 4
    max_plan_rounds: int = 2
    deadline_s: float = 30.0  # soft: checked before a new planning round, never cuts the answer


REWRITE_PROMPT = """You rewrite the user's latest question into a standalone question for a search engine.
Use the earlier conversation only to fill in what the latest question refers to (names, projects, "it", "that one").
If the latest question is already clear on its own, return it unchanged.
Output only the rewritten question, nothing else."""

PLANNER_PROMPT = """You find evidence in a company's internal data (chat, email, tickets, documents, CRM, meeting notes) for a question. You do not answer the question.
- A search of every source with the question as asked has already run; you see its results. If the results cover every part of the question, reply DONE and call no tool.
- Otherwise call up to {max_calls} search tools at once, only for the parts the results do not cover yet. A source-specific tool helps when the missing part is clearly one kind of record; search_all covers every source.
- Write each query as plain keywords taken from the question or from the results you were shown: names, project and product terms, ids and numbers. Never guess or invent a name (a customer, company, person, project) that you have not seen. No quotes, no OR/AND operators.
- When you search more than once, word each search differently."""

QUOTED = re.compile(r'"([^"]*)"')
OPERATOR = re.compile(r"\b(?:OR|AND)\b")


def clean_query(query: str, seen_text: str) -> str:
    """R5b guard against invented names: a quoted phrase stays (without quotes) only if it appears in what the
    planner has seen (the question and the result titles/snippets); otherwise it is removed. Boolean operators are
    removed (the search treats words, not syntax). Returns "" when nothing usable is left."""
    seen = seen_text.lower()
    q = QUOTED.sub(lambda m: m.group(1) if m.group(1).strip() and m.group(1).lower() in seen else " ", query)
    q = OPERATOR.sub(" ", q.replace('"', " "))
    return " ".join(q.split())


class AgentState(TypedDict, total=False):
    question: str
    history: list[dict]  # earlier turns: [{"question": ..., "answer": ...}], oldest first
    standalone: str  # the question after the follow-up rewrite
    anchor_ids: list[str]  # R5b: the anchor search's ranked doc ids (the R3 result list)
    anchor_summary: str  # what the planner sees of the anchor results
    messages: list[dict]  # the planner's conversation (tool calls and results)
    pending: list[dict]  # tool calls from the last planning round: {"id", "name", "arguments", "run"}
    rounds: int
    llm_calls: int  # attempted LLM calls (failed ones count against the budget too)
    searches: list[dict]  # every search run: tool, arguments, documents found, ms, error
    result_lists: list[list[dict]]  # each successful search's ranked documents
    llm: list[LLMResult]  # every successful LLM call, for tokens and cost
    hits: list[dict]  # the fused top K (the sources the UI shows)
    docs: list[dict]  # their full text
    answer: str
    document_ids: list[str]
    notes: list[str]  # fallbacks and skipped steps, for the trace and the eval
    stop_reason: str
    next: str  # set by retrieve: "plan" (another round) or "read"
    cancelled: bool


@dataclass
class AgentContext:
    """Run-scoped things the nodes need (LangGraph passes it as runtime.context; it is not part of the state)."""
    tools: Any  # ToolClient (an MCP session for this question)
    parent: Any  # the request's Langfuse observation
    complete: Callable[..., LLMResult] = gateway.complete
    stream: Callable[[list[dict]], Any] = lambda msgs: gateway.Stream(ANSWERER, msgs)
    budget: Budget = field(default_factory=Budget)
    started: float = field(default_factory=time.perf_counter)
    cancel: threading.Event = field(default_factory=threading.Event)  # set when the client disconnects
    planner_tools: list[dict] = field(default_factory=list)  # filled from the MCP server by run()


def model_name(role: str) -> str:
    return gateway.resolve(role).split("/", 1)[-1]  # "gemini/gemini-3.5-flash-lite" -> what Langfuse prices


def record_llm(obs: Any, res: LLMResult, output: Any) -> None:
    # Langfuse usage buckets must not overlap: "input" = uncached input only (same as the API's answer step).
    obs.update(output=output,
               usage_details={"input": res.input_tokens - res.cached_input_tokens,
                              "input_cached_tokens": res.cached_input_tokens, "output": res.output_tokens},
               cost_details={"total": res.cost_usd} if res.cost_usd is not None else None,
               metadata={"retries": res.retries, "latency_ms": round(res.latency_s * 1000, 1)})


def to_function_schema(tool: dict) -> dict:
    """An MCP tool -> the OpenAI-style function definition LiteLLM sends to the model. Only the JSON-schema keys
    every provider accepts are kept (Gemini rejects some, such as "title" and "pattern")."""
    props = {}
    for name, p in (tool["input_schema"].get("properties") or {}).items():
        props[name] = {k: v for k, v in p.items() if k in ("type", "description", "minimum", "maximum", "enum")}
    return {"type": "function", "function": {
        "name": tool["name"], "description": tool["description"],
        "parameters": {"type": "object", "properties": props, "required": tool["input_schema"].get("required", [])}}}


def format_history(history: list[dict], question: str) -> str:
    lines = []
    for turn in history[-HISTORY_TURNS:]:
        lines.append(f"User: {turn['question']}")
        lines.append(f"Assistant: {turn['answer'][:HISTORY_ANSWER_CHARS]}")
    lines.append(f"Latest question: {question}")
    return "\n".join(lines)


def summarize_results(res: dict | Exception) -> str:
    """What the planner reads back from one search: source, title and snippet per document (no full text)."""
    if isinstance(res, Exception):
        return f"Search failed: {type(res).__name__}"
    docs = res.get("documents") or []
    if not docs:
        return "No documents found."
    return "\n".join(f"{i}. [{d['source_type']}] {d['title'][:120]}: {d.get('snippet', '')}"
                     for i, d in enumerate(docs, 1))


# ---- nodes ----

def route(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    ctx, question = runtime.context, state["question"]
    history = state.get("history") or []
    if not history:
        return {"standalone": question}
    msgs = [{"role": "system", "content": REWRITE_PROMPT},
            {"role": "user", "content": format_history(history, question)}]
    with step(ctx.parent, "rewrite-follow-up", "generation", input=msgs, model=model_name(PLANNER),
              metadata={"turns": len(history[-HISTORY_TURNS:])}) as obs:
        try:
            res = ctx.complete(PLANNER, msgs, max_retries=2)
        except Exception as e:  # noqa: BLE001 - search with the question as asked
            obs.update(**warn_if(True, f"rewrite failed, question used as asked: {type(e).__name__}"))
            return {"standalone": question, "llm_calls": 1, "notes": ["rewrite-failed"]}
        standalone = res.text.strip().strip('"').strip() or question
        standalone = standalone[:2000]
        record_llm(obs, res, standalone)
    return {"standalone": standalone, "llm_calls": 1, "llm": [res]}


def anchor(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    """R5b: the R3 search of the question as asked, before any planning. No LLM call."""
    ctx = runtime.context
    args = {"query": state["standalone"]}
    with step(ctx.parent, "anchor-search", "tool", input={"tool": ANCHOR_TOOL, "arguments": args}) as obs:
        res = ctx.tools.call_many([(ANCHOR_TOOL, args)])[0]
        failed = isinstance(res, Exception)
        docs = [] if failed else res.get("documents") or []
        search = {"tool": ANCHOR_TOOL, "arguments": args, "documents": len(docs), "anchor": True,
                  "server_ms": None if failed else res.get("took_ms"),
                  "error": f"{type(res).__name__}: {res}"[:200] if failed else None}
        obs.update(output=search, **warn_if(failed, "anchor search failed"))
    update: dict = {"searches": [search], "result_lists": [docs] if docs else [],
                    "anchor_ids": [d["doc_id"] for d in docs], "anchor_summary": summarize_results(res)}
    if failed:
        update["notes"] = list(state.get("notes", [])) + ["anchor-failed"]
    return update


def plan(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    ctx, b = runtime.context, runtime.context.budget
    rounds = state.get("rounds", 0) + 1
    left = b.max_searches - len(state.get("searches", []))
    llm, notes = list(state.get("llm", [])), list(state.get("notes", []))
    messages = state.get("messages") or [
        {"role": "system", "content": PLANNER_PROMPT.format(max_calls=left)},
        {"role": "user", "content": f"Question: {state['standalone']}\n\n"
                                    f"Results of search_all for the question as asked:\n"
                                    f"{state.get('anchor_summary') or 'No documents found.'}"}]
    # Only when there is no evidence at all (the anchor failed or found nothing): the R3 search of the question.
    fallback = [] if state.get("result_lists") else [
        {"id": None, "name": FALLBACK_TOOL, "arguments": {"query": state["standalone"]}, "run": True}]
    allowed = {t["function"]["name"] for t in ctx.planner_tools}
    seen_text = "\n".join(m["content"] for m in messages if isinstance(m.get("content"), str))
    with step(ctx.parent, "plan-searches", "generation", input=messages, model=model_name(PLANNER),
              metadata={"round": rounds, "searches_left": left, "tools": sorted(allowed)}) as obs:
        try:
            res = ctx.complete(PLANNER, messages, tools=ctx.planner_tools, max_retries=2)
        except Exception as e:  # noqa: BLE001
            obs.update(level="WARNING", status_message=f"planner failed: {type(e).__name__}")
            # Answer from the evidence we have (the anchor); with none at all, round 1 runs the R3 search.
            return {"rounds": b.max_plan_rounds if rounds == 1 else rounds,
                    "llm_calls": state.get("llm_calls", 0) + 1, "pending": fallback if rounds == 1 else [],
                    "notes": notes + [f"planner-failed-round-{rounds}"]}
        llm.append(res)
        valid, cleaned = [], 0
        for c in res.tool_calls:
            q = c["arguments"].get("query")
            if c["name"] not in allowed or not isinstance(q, str):
                continue
            q2 = clean_query(q, seen_text)
            cleaned += q2 != " ".join(q.split())
            if q2:
                valid.append({**c, "arguments": {**c["arguments"], "query": q2}})
        if cleaned:
            notes.append(f"queries-cleaned-round-{rounds}-{cleaned}")
        pending = [{**c, "run": i < left} for i, c in enumerate(valid)]
        record_llm(obs, res, {"text": res.text, "tool_calls": res.tool_calls})
    update: dict = {"rounds": rounds, "llm_calls": state.get("llm_calls", 0) + 1, "llm": llm, "notes": notes}
    if res.tool_calls and not valid:
        notes.append(f"planner-invalid-calls-round-{rounds}")
    if valid and len(valid) == len(res.tool_calls) and res.assistant_message:
        # The model's own message goes back unchanged (it carries Gemini's thought signatures), then one tool
        # result per call in retrieve, as the tool-calling protocol requires.
        update["messages"] = messages + [res.assistant_message]
        update["pending"] = pending
    elif valid:
        # Some calls were unusable: run the valid ones but end planning (the conversation can't be continued
        # without a result for every call the model made).
        update["pending"] = pending
        update["rounds"] = b.max_plan_rounds
    elif rounds == 1 and fallback:
        update["pending"] = fallback  # no evidence and no usable search: the R3 search of the question
        update["rounds"] = b.max_plan_rounds
        notes.append("planner-no-tool-call-fallback")
    else:
        update["pending"] = []
        update["stop_reason"] = "planner-done"
    return update


def retrieve(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    ctx = runtime.context
    pending = state.get("pending", [])
    run = [c for c in pending if c["run"]]
    with step(ctx.parent, "call-mcp-tools", "tool", input=[{"tool": c["name"], "arguments": c["arguments"]}
                                                           for c in pending]) as obs:
        t0 = time.perf_counter()
        results = ctx.tools.call_many([(c["name"], c["arguments"]) for c in run])
        took_ms = round((time.perf_counter() - t0) * 1000, 1)
        searches, lists = list(state.get("searches", [])), list(state.get("result_lists", []))
        by_id: dict[str, dict | Exception] = {}
        for c, res in zip(run, results):
            by_id[id(c)] = res
            docs = [] if isinstance(res, Exception) else res.get("documents") or []
            searches.append({"tool": c["name"], "arguments": c["arguments"], "documents": len(docs),
                             "server_ms": None if isinstance(res, Exception) else res.get("took_ms"),
                             "error": f"{type(res).__name__}: {res}"[:200] if isinstance(res, Exception) else None})
            if docs:
                lists.append(docs)
        obs.update(output=searches[len(searches) - len(run):],
                   metadata={"round_ms": took_ms, "skipped_over_budget": sum(1 for c in pending if not c["run"])},
                   **warn_if(any(isinstance(r, Exception) for r in results), "a tool call failed"))
    update: dict = {"searches": searches, "result_lists": lists, "pending": [],
                    "next": next_step(state, len(searches), ctx)}
    if state.get("messages") and pending and pending[0]["id"] is not None:
        tool_msgs = []
        for c in pending:
            res = by_id.get(id(c), None)
            content = summarize_results(res) if c["run"] else "Not run: the search budget is used up."
            tool_msgs.append({"role": "tool", "tool_call_id": c["id"], "name": c["name"], "content": content})
        update["messages"] = state["messages"] + tool_msgs
    return update


def anchored_fusion(anchor_ids: list[str], lists: list[list[str]], k: int = K, keep: int = ANCHOR_KEEP,
                    rrf_k: int = RRF_K) -> list[tuple[str, float]]:
    """R5b: the anchor's top `keep` documents first (in the anchor's order), then the best other documents by RRF
    over every list, up to k. Each document keeps its RRF score. Added searches can add evidence but can never push
    out what the baseline search ranked highest."""
    fused = rrf(lists, rrf_k)
    score = dict(fused)
    out = [(i, score.get(i, 0.0)) for i in anchor_ids[:keep]]
    chosen = {i for i, _ in out}
    out += [(i, s) for i, s in fused if i not in chosen][:k - len(out)]
    return out


def read(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    """Anchored fusion of the searches, keep the top K, read their full text through the MCP get_document tool."""
    ctx = runtime.context
    lists = state.get("result_lists", [])
    best: dict[str, dict] = {}
    for docs in lists:
        for rank, d in enumerate(docs, 1):
            if d["doc_id"] not in best or rank < best[d["doc_id"]]["_rank"]:
                best[d["doc_id"]] = {**d, "_rank": rank}
    fused = anchored_fusion(state.get("anchor_ids") or [], [[d["doc_id"] for d in docs] for docs in lists])
    hits = [{**{k: v for k, v in best[i].items() if k != "_rank"}, "score": s} for i, s in fused]
    with step(ctx.parent, "read-documents", "retriever", input=[h["doc_id"] for h in hits],
              metadata={"searches": len(lists), "rrf_k": RRF_K, "k": K, "anchor_keep": ANCHOR_KEEP}) as obs:
        results = ctx.tools.call_many([("get_document", {"doc_id": h["doc_id"]}) for h in hits])
        docs: list[dict] = []
        failed = 0
        for res in results:
            if isinstance(res, Exception):
                failed += 1
            else:
                docs.extend(res.get("documents") or [])
        obs.update(output=[{"doc_id": d["doc_id"], "source_type": d["source_type"], "title": d["title"],
                            "chars": len(d["content"])} for d in docs],
                   **warn_if(failed > 0, f"{failed} get_document calls failed"))
    get_stream_writer()({"sources": hits})
    notes = list(state.get("notes", [])) + ([f"get-document-failed-{failed}"] if failed else [])
    return {"hits": hits, "docs": docs, "notes": notes}


def draft(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    ctx, write = runtime.context, get_stream_writer()
    docs = state.get("docs", [])
    messages = build_messages(state["standalone"], docs)
    call = ctx.stream(messages)
    with step(ctx.parent, "generate-answer", "generation", input=messages, model=model_name(ANSWERER),
              metadata={"litellm_model": gateway.resolve(ANSWERER),
                        "prompt": "answer.py SYSTEM_PROMPT (R0, no guardrails)",
                        "system_prompt_chars": len(SYSTEM_PROMPT)}) as gen:
        parts: list[str] = []
        pieces = iter(call)
        try:
            for piece in pieces:
                parts.append(piece)
                write({"token": piece})
                if ctx.cancel.is_set():  # the client left: stop reading (and paying for) the model's stream
                    gen.update(output="".join(parts), level="WARNING", status_message="client disconnected",
                               completion_start_time=call.first_token_at)
                    return {"answer": "".join(parts), "cancelled": True}
        finally:
            pieces.close()
        res = call.result
        gen.update(completion_start_time=call.first_token_at, metadata={"model_ttft_ms": round((call.ttft_s or 0) * 1000, 1)})
        record_llm(gen, res, res.text)
    return {"answer": res.text, "document_ids": cited_ids(res.text, docs),
            "llm": list(state.get("llm", [])) + [res], "llm_calls": state.get("llm_calls", 0) + 1}


def verify(state: AgentState, runtime: Runtime[AgentContext]) -> dict:
    """R5: a pass-through, so the graph already has its final shape. R6 adds the checks and the retry-once loop."""
    with step(runtime.context.parent, "verify-answer", "guardrail", input={"document_ids": state.get("document_ids")},
              metadata={"checks": "none (R6 guardrails rung)"}) as obs:
        obs.update(output={"passed": None})
    return {}


# ---- edges ----

def after_plan(state: AgentState) -> str:
    return "retrieve" if any(c["run"] for c in state.get("pending", [])) else "read"


def next_step(state: AgentState, n_searches: int, ctx: AgentContext) -> str:
    """After a search round: plan again only if every budget still allows it."""
    b = ctx.budget
    if state.get("rounds", 0) >= b.max_plan_rounds or n_searches >= b.max_searches:
        return "read"
    if state.get("llm_calls", 0) + 2 > b.max_llm_calls:  # another planning round + the answer must both fit
        return "read"
    if time.perf_counter() - ctx.started > b.deadline_s or ctx.cancel.is_set():
        return "read"
    return "plan"


def after_retrieve(state: AgentState) -> str:
    return state.get("next", "read")


def warn_if(cond: bool, message: str) -> dict:
    return {"level": "WARNING", "status_message": message} if cond else {}


def stop_reason(state: AgentState, b: Budget) -> str:
    if state.get("stop_reason"):
        return state["stop_reason"]
    if len(state.get("searches", [])) >= b.max_searches:
        return "search-budget"
    if state.get("rounds", 0) >= b.max_plan_rounds:
        return "round-budget"
    return "llm-or-time-budget"


def build_graph():
    g = StateGraph(AgentState, context_schema=AgentContext)
    g.add_node("route", route)
    g.add_node("anchor", anchor)
    g.add_node("plan", plan)
    g.add_node("retrieve", retrieve)
    g.add_node("read", read)
    g.add_node("draft", draft)
    g.add_node("verify", verify)
    g.add_edge(START, "route")
    g.add_edge("route", "anchor")
    g.add_edge("anchor", "plan")
    g.add_conditional_edges("plan", after_plan, ["retrieve", "read"])
    g.add_conditional_edges("retrieve", after_retrieve, ["plan", "read"])
    g.add_edge("read", "draft")
    g.add_edge("draft", "verify")
    g.add_edge("verify", END)
    return g.compile()


GRAPH = build_graph()


def run(ctx: AgentContext, question: str, history: list[dict] | None = None) -> Iterator[tuple[str, Any]]:
    """Run the agent for one question. Yields ("sources", hits), ("token", text) ... and finally ("final", state)
    with the whole end state (answer, cited ids, searches, LLM calls, notes)."""
    ctx.planner_tools = [to_function_schema(t) for t in ctx.tools.list_tools() if t["name"].startswith("search_")]
    final: dict = {}
    for mode, chunk in GRAPH.stream({"question": question, "history": history or []}, context=ctx,
                                    stream_mode=["custom", "values"]):
        if mode == "custom":
            kind, value = next(iter(chunk.items()))
            yield kind, value
        else:
            final = chunk
    final["stop_reason"] = stop_reason(final, ctx.budget)
    yield "final", final
