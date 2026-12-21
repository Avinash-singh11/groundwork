"""Groundwork API: answers a question over the 512K documents and streams the answer with Server-Sent Events (SSE).

  POST /api/ask      {"question": "..."}  ->  text/event-stream of events:
      sources  the 10 retrieved documents (id, source, title, BM25 rank, vector rank, snippet = ~300-character
               quote from the doc's best-matching chunk), sent before any answer text
      token    one piece of answer text, as the model writes it
      checking (pipeline "guarded" only) the answer text is complete and its evidence check has started
      verify   (pipeline "guarded" only) the evidence check of the text just streamed: per quote found or not, per
               sentence supported / unsupported / conflict / no_claim, passed true | false | null (= unverified)
      retract  (pipeline "guarded" only) the streamed answer failed the check and is withdrawn: clear it; the retry's
               tokens follow
      done     cited doc ids, timings (retrieve, TTFT, total), tokens, list-price cost, Langfuse trace link;
               "guarded" adds `answer` (the final text to show: it can differ from the streamed text when failed
               sentences were removed), `evidence` (verified quotes of the cited docs) and `guardrails` (the record)
      error    a short message; the stream then ends
  GET  /api/health   database reachable -> {"status": "ok"}
  GET  /api/config   the pipelines this server runs and their settings (saved by the eval harness with each run)

Public-link protection (Day 7): /api/ask answers HTTP 429 + Retry-After past RATE_LIMIT_PER_IP_HOUR (default 10) or
RATE_LIMIT_PER_DAY (default 300; 0 turns a limit off), see ratelimit.py. CORS allows only the origins in
CORS_ORIGINS (comma-separated; default http://localhost:3000), so other websites can't call the API from a browser.

Live configuration (decision 2026-11-29): R3 hybrid-fixed retrieval with no reranker, plus the R0 answer prompt.
Day 8 (R5): a second pipeline, the LangGraph agent (groundwork/agent/graph.py) searching through the MCP server
(groundwork/tools/server.py). Request body {"question", "history": [{"question", "answer"}...], "pipeline"}:
pipeline "hybrid" (R3) or "agent" (R5); omitted = the PIPELINE env value (default "hybrid"), so the live link serves
only a measured configuration. history = earlier turns of the thread; only the agent uses it (follow-up rewrite).
For the agent, `done.llm` totals every model call of the question and `done.agent` lists its searches.
Day 9 (R6): pipeline "guarded" = the R3 hybrid search + the guardrails (groundwork/guardrails): the answer prompt asks
for an EVIDENCE block of exact quotes; each quote is checked word for word in its document (code), each sentence is
checked against the verified quotes by the support judge (role "verifier"); a failure is retried once with feedback;
still failing: only supported sentences are kept, or the answer is refused when none are left.
Day 10: `done` (and `error`) carry `steps`, every traced step with its start and duration, for the UI's trace panel.
Day 11 (R7): pipeline "fast" = semantic cache (Redis) -> router (small model) -> fast path (the R3 search with BM25 and
vector search in parallel, one answer call with a backup model) or the R5b agent. `done` adds `route` and `cache`.
R7b: env FAST_ROUTER=off turns the router off: every "fast" question takes the fast path (R7 showed the router on the
critical path, ~+0.5 s to the first token, and its agent path below R3 on the questions it picked).
Day 12 (R8): field "answerer" (hybrid pipeline only) names another answer model from configs/models.yaml r8_answerers.

Run on the VM (inside infra/): docker compose up -d --build backend
Tests on the laptop (fake search and model, no database): python -I -m pytest backend/tests
"""
import os
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal

import anyio
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field, StringConstraints

from groundwork.llm import gateway
from groundwork.api.ratelimit import RateLimiter
from groundwork.guardrails import quotes as gq
from groundwork.guardrails import verify as gv
from groundwork.llm.answer import GUARDED_SYSTEM_PROMPT, SYSTEM_PROMPT, build_messages, cited_ids
from groundwork.observability.tracing import Timeline, make_client, step

K = 10  # documents given to the answer model (same as the R0 answer run)
STRATEGY = "fixed"  # decision 2026-11-28: fixed chunks for all later rungs
ANSWERER = "answerer"  # role in configs/models.yaml
PROVIDER = "Google AI Studio, free tier"  # written next to every latency number
PROVIDERS = {"gemini": "Google AI Studio, free tier", "cerebras": "Cerebras, trial", "groq": "Groq, free tier"}
PIPELINES = ("hybrid", "guarded", "agent", "fast")
MAX_ATTEMPTS = 2  # guarded: the first answer + one retry with feedback
ROUTER_DEADLINE_S = 2.5  # R7: a router slower than this sends the question down the fast path

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Turn(BaseModel):
    """One earlier question and its answer, from the same conversation thread (the UI keeps them)."""
    question: Question
    answer: Annotated[str, StringConstraints(max_length=20_000)]


class AskRequest(BaseModel):
    # Checked before streaming starts, so a bad request gets HTTP 422 instead of a broken stream.
    # Whitespace is stripped first, so "   " counts as empty.
    question: Question
    history: Annotated[list[Turn], Field(max_length=10)] = []  # oldest first; the agent reads the last 3
    pipeline: Literal["hybrid", "guarded", "agent", "fast"] | None = None  # None = the server's PIPELINE setting
    # R8: another answer model for the hybrid pipeline, by full id; must be in configs/models.yaml r8_answerers
    answerer: Annotated[str, StringConstraints(max_length=100)] | None = None


@dataclass
class Services:
    """What a request needs. The real ones are built at startup; tests pass fakes (no database, no model calls)."""
    langfuse: Any
    retrieve: Callable[[str, Any], tuple[list[dict], list[dict]]]  # (question, parent observation) -> (hits, docs)
    stream: Callable[[list[dict]], gateway.Stream]  # messages -> a streamed model call
    trace_url: Callable[[str], str | None]
    health: Callable[[], None]  # raises if the database is unreachable
    config: dict  # retrieval settings, recorded on every trace
    close: Callable[[], None] = lambda: None
    # Day 8: the R5 agent. (question, history, parent observation, cancel event) -> ("sources" | "token" | "final",
    # value) items; None = the agent is not available on this server (no MCP_URL).
    agent: Callable[[str, list[dict], Any, threading.Event], Iterator[tuple[str, Any]]] | None = None
    agent_config: dict = field(default_factory=dict)
    default_pipeline: str = "hybrid"
    # Day 9 (R6): the support judge, messages -> LLMResult (role "verifier"); None = no guarded pipeline here.
    verify: Callable[[list[dict]], Any] | None = None
    guarded_config: dict = field(default_factory=dict)
    # R8: (messages, model id, use the backup model) -> a streamed call on that model; None = only `stream`.
    stream_model: Callable[[list[dict], str, bool], Any] | None = None
    # R7 ("fast"): question -> normalised query vector; the semantic cache; question -> router.Route.
    # retrieve then also accepts qvec= (reuse the vector) and parallel=True (BM25 next to the vector search).
    embed: Callable[[str], Any] | None = None
    cache: Any = None
    route: Callable[[str], Any] | None = None
    fast_config: dict = field(default_factory=dict)


def build_services() -> Services:
    """Real services: Postgres connection pool, bge query encoder (loaded once), Langfuse client, Gemini stream."""
    from pgvector.psycopg import register_vector
    from psycopg_pool import ConnectionPool

    from groundwork.retrieval import bm25_pg, hybrid, snippet, vector

    lf = make_client()
    # The trace link needs the Langfuse project id: one network lookup, cached by the client. Doing it here keeps it
    # out of the first user's wait (measured: ~0.8 s). A wrong key fails here, at startup, not mid-request.
    if not lf.get_trace_url(trace_id="0" * 32):
        raise SystemExit("Langfuse project lookup failed: check LANGFUSE_* keys and LANGFUSE_BASE_URL")
    pw = os.environ.get("POSTGRES_PASSWORD")
    if not pw:
        raise SystemExit("POSTGRES_PASSWORD is not set")
    pool = ConnectionPool(
        kwargs={"host": os.environ.get("POSTGRES_HOST", "127.0.0.1"), "port": int(os.environ.get("POSTGRES_PORT", "5432")),
                "user": os.environ.get("POSTGRES_USER", "groundwork"), "dbname": os.environ.get("POSTGRES_DB", "groundwork"),
                "password": pw, "autocommit": True},
        configure=register_vector, min_size=1, max_size=6, open=True)  # R7: a fast-path question holds 2 at once
    enc = vector.Encoder()
    # ef_search 250 = what vector.search picks for depth 50 x 5 chunks per doc; the same as the official R3 run.
    config = {"retriever": f"hybrid-{STRATEGY}", "k": K, "depth_per_list": hybrid.DEPTH, "rrf_k": hybrid.RRF_K,
              "ef_search": 250, "reranker": None, "embedding_model": vector.MODEL_REPO}

    def search_bm25(conn: Any, question: str, parent: Any) -> list[dict]:
        with step(parent, "search-bm25", "retriever", input=question) as obs:
            kw = bm25_pg.search(conn, question, k=hybrid.DEPTH)
            obs.update(output=[{"rank": i, "doc_id": h["doc_id"], "title": h["title"]} for i, h in enumerate(kw, 1)],
                       metadata={"index": "docs BM25 (pg_search)", "depth": hybrid.DEPTH})
        return kw

    def search_vector(conn: Any, question: str, qvec: Any, parent: Any) -> list[dict]:
        with step(parent, "search-vector", "retriever", input=question) as obs:
            vec = vector.search(conn, enc, question, k=hybrid.DEPTH, strategy=STRATEGY, ef_search=250, qvec=qvec)
            obs.update(output=[{"rank": i, "doc_id": h["doc_id"], "title": h["title"]} for i, h in enumerate(vec, 1)],
                       metadata={"index": f"chunks_{STRATEGY} HNSW (pgvector)", "depth": hybrid.DEPTH,
                                 "ef_search": 250})
        return vec

    def embed_step(question: str, parent: Any) -> Any:
        with step(parent, "embed-query", "embedding", input=question, model="bge-small-en-v1.5") as obs:
            qvec = enc.encode_query(question)
            obs.update(output={"dimensions": int(qvec.shape[0])})
        return qvec

    def retrieve(question: str, parent: Any, qvec: Any = None, parallel: bool = False) -> tuple[list[dict], list[dict]]:
        """R3: embed, BM25, vector search, one after another on one connection. R7 (parallel=True): BM25 runs on a
        second pooled connection in a worker thread while this thread embeds (unless qvec is given) and runs the
        vector search; the two lists meet at the RRF fusion, so the results are the same as R3's."""
        if parallel:
            box: dict = {}

            def bm25_thread() -> None:
                try:
                    with pool.connection() as conn2:
                        box["kw"] = search_bm25(conn2, question, parent)
                except Exception as e:  # raised again below, in the request's thread
                    box["error"] = e

            t = threading.Thread(target=bm25_thread, name="bm25", daemon=True)
            t.start()
            with pool.connection() as conn:
                qvec = qvec if qvec is not None else embed_step(question, parent)
                vec = search_vector(conn, question, qvec, parent)
            t.join()
            if "error" in box:
                raise box["error"]
            kw = box["kw"]
        with pool.connection() as conn:  # held only for retrieval, released before the model call
            if not parallel:
                qvec = qvec if qvec is not None else embed_step(question, parent)
                kw = search_bm25(conn, question, parent)
                vec = search_vector(conn, question, qvec, parent)
            with step(parent, "fuse-rrf", "span", input={"bm25_hits": len(kw), "vector_hits": len(vec)}) as obs:
                hits = hybrid.fuse(kw, vec, K, hybrid.RRF_K)
                obs.update(output=hits, metadata={"rrf_k": hybrid.RRF_K, "k": K})
            with step(parent, "fetch-documents", "retriever", input=[h["doc_id"] for h in hits]) as obs:
                docs = hybrid.fetch_docs(conn, [h["doc_id"] for h in hits])
                obs.update(output=[{"doc_id": d["doc_id"], "source_type": d["source_type"], "title": d["title"],
                                    "chars": len(d["content"])} for d in docs])
            with step(parent, "select-snippets", "span", input=[h["doc_id"] for h in hits]) as obs:
                chunks = snippet.best_chunks(conn, qvec, [h["doc_id"] for h in hits], STRATEGY)
                for h in hits:  # display text for the UI's source cards; the model still reads the full docs
                    h["snippet"] = snippet.make_snippet(chunks.get(h["doc_id"], ""), question)
                obs.update(output=[{"doc_id": h["doc_id"], "snippet": h["snippet"]} for h in hits],
                           metadata={"width": snippet.WIDTH})
        return hits, docs

    def health() -> None:
        with pool.connection() as conn:
            conn.execute("SELECT 1")

    def close() -> None:
        pool.close()
        lf.shutdown()  # sends any traces still in the buffer

    agent, agent_config = None, {}
    mcp_url = os.environ.get("MCP_URL", "").strip()  # compose: http://mcp:8001/mcp
    if mcp_url:
        from dataclasses import asdict

        from groundwork.agent import graph
        from groundwork.agent.toolclient import ToolClient

        agent_config = {"pipeline": "agent", "retriever": "hybrid-fixed via MCP tools (no reranker)", "k": graph.K,
                        "anchor": f"{graph.ANCHOR_TOOL} on the question as asked (= the R3 search)",
                        "fusion": f"anchored: anchor top {graph.ANCHOR_KEEP} kept, then RRF k{graph.RRF_K} "
                                  "over all searches",
                        "query_guard": "quoted names not seen and OR/AND removed", "budget": asdict(graph.Budget()),
                        "planner": gateway.resolve(graph.PLANNER), "mcp_url": mcp_url}

        def agent(question: str, history: list[dict], parent: Any, cancel: threading.Event):
            with ToolClient(mcp_url) as tools:  # one MCP session per question
                yield from graph.run(graph.AgentContext(tools=tools, parent=parent, cancel=cancel), question, history)

    # R6: reasoning_effort low = the verifier thinks briefly (gpt-oss counts its reasoning against Groq's 8K TPM).
    def verify(messages: list[dict]):
        return gateway.complete(gv.VERIFIER, messages, reasoning_effort="low")

    guarded_config = {**config, "pipeline": "guarded", "prompt": "answer.py GUARDED_SYSTEM_PROMPT (R6)",
                      "verifier": gateway.resolve(gv.VERIFIER), "max_attempts": MAX_ATTEMPTS,
                      "min_quote_words": gq.MIN_QUOTE_WORDS, "short_quote_rule": "whole document line, "
                      f"at least {gq.MIN_LINE_WORDS} words",
                      "quote_match": "exact after case/space/punctuation normalising",
                      "on_final_failure": "keep supported sentences; none left -> refuse"}

    # R7: the semantic cache lives in Redis (compose service `redis`); without REDIS_URL the fast pipeline runs
    # uncached. A Redis that can't be reached at startup stops the server, like a wrong Langfuse key.
    from groundwork.cache import semantic
    from groundwork.llm import router

    cache = None
    redis_url = os.environ.get("REDIS_URL", "").strip()  # compose: redis://redis:6379/0
    if redis_url:
        import redis

        r = redis.Redis.from_url(redis_url, socket_timeout=2, socket_connect_timeout=2)
        r.ping()
        cache = semantic.SemanticCache(r)
    router_on = fast_router_from_env()
    fast_config = {**config, "pipeline": "fast", "parallel_search": "BM25 on a 2nd connection next to embed+vector",
                   "cache": ({"store": "redis", "threshold": cache.threshold, "max_entries": cache.max_entries,
                              "ttl_s": cache.ttl_s, "embedding": vector.MODEL_REPO} if cache else None),
                   "router": router.model() if router_on else None,
                   "paths": {"fast": "R3 search + R0 prompt, answerer backup "
                                     f"{gateway.FALLBACKS.get(gateway.resolve(ANSWERER))}",
                             "agent": "R5b agent" if agent and router_on else None}}

    default = os.environ.get("PIPELINE", "hybrid").strip() or "hybrid"
    if default not in PIPELINES or (default == "agent" and agent is None):
        raise SystemExit(f"PIPELINE={default!r} is not usable (choose hybrid, guarded, agent or fast; agent needs "
                         "MCP_URL)")
    return Services(langfuse=lf, retrieve=retrieve, stream=lambda msgs: gateway.Stream(ANSWERER, msgs),
                    trace_url=lambda tid: lf.get_trace_url(trace_id=tid), health=health, config=config, close=close,
                    agent=agent, agent_config=agent_config, default_pipeline=default, verify=verify,
                    guarded_config=guarded_config,
                    stream_model=lambda msgs, model, fallback: gateway.Stream(model, msgs, fallback=fallback),
                    embed=enc.encode_query, cache=cache, route=router.route if router_on else None,
                    fast_config=fast_config)


def fast_router_from_env() -> bool:
    """FAST_ROUTER: "on" (default, the R7 run) or "off" (R7b: no router, every question takes the fast path)."""
    value = os.environ.get("FAST_ROUTER", "on").strip().lower() or "on"
    if value not in ("on", "off"):
        raise SystemExit(f"FAST_ROUTER={value!r}: use on or off")
    return value == "on"


def ms(seconds: float) -> float:
    return round(seconds * 1000, 1)


def provider_of(model_id: str) -> str:
    return PROVIDERS.get(model_id.split("/", 1)[0], model_id.split("/", 1)[0])


def answer_events(svc: Services, question: str, history: list[dict] | None = None,
                  pipeline: str | None = None, answerer: str | None = None) -> Iterator[ServerSentEvent]:
    """One question -> the SSE events, with one Langfuse trace around the whole request.
    Day 10: every step is also recorded in a Timeline; `done` and `error` carry it as `steps` (the trace panel)."""
    t0 = time.perf_counter()
    pipeline = pipeline or svc.default_pipeline
    history = history or []
    config = {"agent": svc.agent_config, "guarded": svc.guarded_config, "fast": svc.fast_config}.get(pipeline,
                                                                                                    svc.config)
    answerer_id = answerer or gateway.resolve(ANSWERER)
    timeline = Timeline(t0)
    # Trace input = the question only (earlier turns would make traces unreadable); their count goes in metadata.
    root = timeline.wrap(svc.langfuse.start_observation(
        name="answer-question", as_type="span", input=question,
        metadata={**config, "pipeline": pipeline, "history_turns": len(history),
                  "answerer": answerer_id, "provider": provider_of(answerer_id),
                  "commit": os.environ.get("GIT_COMMIT", "unknown")}))
    events = pipeline_events(svc, root, question, history, pipeline, answerer, t0)
    try:
        for event in events:
            if event.event in ("done", "error"):
                event = ServerSentEvent(event=event.event, data={**event.data, "steps": timeline.export()})
            yield event
    finally:
        events.close()  # a client that left mid-answer: the pipeline's GeneratorExit handling runs now, not at GC


def pipeline_events(svc: Services, root: Any, question: str, history: list[dict], pipeline: str,
                    answerer: str | None, t0: float) -> Iterator[ServerSentEvent]:
    # Day 7: the UI's "View trace" link must open for anyone, not only the Langfuse project owner. A public trace is
    # readable by whoever has its link (the id is random, so it can't be guessed). Contents: the visitor's question,
    # the public benchmark documents, the answer and timings; no keys or personal data of ours.
    root.set_trace_as_public()
    trace_url = None
    try:
        trace_url = svc.trace_url(root.trace_id)
    except Exception:  # a missing link must never fail the answer; the trace itself is still sent
        pass
    try:
        if pipeline == "agent":
            yield from agent_answer_events(svc, root, question, history, t0, trace_url)
        elif pipeline == "guarded":
            yield from guarded_answer_events(svc, root, question, t0, trace_url)
        elif pipeline == "fast":
            yield from fast_answer_events(svc, root, question, history, t0, trace_url)
        else:
            yield from hybrid_answer_events(svc, root, question, t0, trace_url, answerer)
    except GeneratorExit:  # the client closed the connection mid-answer
        root.update(level="WARNING", status_message="client disconnected before the answer finished")
        raise
    except Exception as e:
        root.update(level="ERROR", status_message=f"{type(e).__name__}: {e}"[:500])
        # The client gets the error type only: provider messages can be long and are not for end users.
        yield ServerSentEvent(event="error", data={"message": f"answer failed ({type(e).__name__})",
                                                   "trace_url": trace_url})
    finally:
        root.end()


def retrieve_events(svc: Services, root: Any, question: str, t0: float):
    """The R3 hybrid search as one traced step, then the `sources` event. Returns (hits, docs, retrieve seconds)."""
    with step(root, "retrieve-documents", "retriever", input=question, metadata=svc.config) as obs:
        hits, docs = svc.retrieve(question, obs)
        obs.update(output=[{"doc_id": h["doc_id"], "title": h["title"]} for h in hits])
    retrieve_s = time.perf_counter() - t0
    yield ServerSentEvent(event="sources", data={"documents": hits, "retrieve_ms": ms(retrieve_s)})
    return hits, docs, retrieve_s


def stream_answer(svc: Services, root: Any, messages: list[dict], t0: float, name: str, prompt_label: str,
                  system_prompt: str, call: Any = None):
    """One streamed answer call as a traced generation; yields `token` events.
    Returns (LLMResult, first-token seconds since t0). call = a prepared stream (R7 backup model, R8 other model)."""
    call = call if call is not None else svc.stream(messages)
    model_name = call.model_id.split("/", 1)[-1]  # "gemini/gemini-3.5-flash-lite" -> model name Langfuse shows
    with step(root, name, "generation", input=messages, model=model_name,
              metadata={"provider": provider_of(call.model_id), "litellm_model": call.model_id,
                        "prompt": prompt_label, "system_prompt_chars": len(system_prompt)}) as gen:
        first_s = None
        parts: list[str] = []
        pieces = iter(call)
        try:
            for piece in pieces:
                if first_s is None:
                    first_s = time.perf_counter() - t0
                parts.append(piece)
                yield ServerSentEvent(event="token", data={"text": piece})
        except GeneratorExit:  # client gone mid-answer: keep what the user did see, for debugging
            gen.update(output="".join(parts), level="WARNING", status_message="client disconnected mid-answer",
                       completion_start_time=call.first_token_at)
            raise
        finally:
            pieces.close()  # stop reading the model's stream
        res = call.result
        fell_back = getattr(res, "fallback_from", None)
        gen.update(output=res.text, completion_start_time=call.first_token_at, usage_details=usage(res),
                   cost_details={"total": res.cost_usd} if res.cost_usd is not None else None,
                   metadata={"retries": res.retries, "model_ttft_ms": ms(call.ttft_s or 0),
                             **({"fallback_from": fell_back, "answered_by": res.model} if fell_back else {})},
                   **({"model": res.model.split("/", 1)[-1], "level": "WARNING",
                       "status_message": f"{fell_back} failed; answered by the backup model {res.model}"}
                      if fell_back else {}))
    return res, first_s


def usage(res: Any) -> dict:
    """Langfuse usage buckets must not overlap: "input" = uncached input only."""
    return {"input": res.input_tokens - res.cached_input_tokens, "input_cached_tokens": res.cached_input_tokens,
            "output": res.output_tokens}


def hybrid_answer_events(svc: Services, root: Any, question: str, t0: float,
                         trace_url: str | None, answerer: str | None = None) -> Iterator[ServerSentEvent]:
    """R3 (the live configuration): one hybrid search, then one streamed answer.
    R8: answerer = another model id for the answer call (same search, same prompt), no backup model."""
    hits, docs, retrieve_s = yield from retrieve_events(svc, root, question, t0)
    messages = build_messages(question, docs)
    call = svc.stream_model(messages, answerer, False) if answerer else None
    res, first_s = yield from stream_answer(svc, root, messages, t0, "generate-answer",
                                            "answer.py SYSTEM_PROMPT (R0, no guardrails)", SYSTEM_PROMPT, call)
    cited = cited_ids(res.text, docs)
    total_s = time.perf_counter() - t0
    timings = {"retrieve_ms": ms(retrieve_s), "ttft_ms": ms(first_s) if first_s is not None else None,
               "total_ms": ms(total_s)}
    root.update(output={"answer": res.text, "document_ids": cited}, metadata={"timings": timings})
    yield ServerSentEvent(event="done", data={
        "document_ids": cited, "timings": timings, "provider": provider_of(res.model),
        "llm": llm_record(res), "trace_url": trace_url})


def llm_record(res: Any) -> dict:
    """The `done.llm` fields for one answer call."""
    return {"model": res.model, "calls": 1, "input_tokens": res.input_tokens,
            "cached_input_tokens": res.cached_input_tokens, "output_tokens": res.output_tokens,
            "cost_usd": res.cost_usd, "retries": res.retries,
            **({"fallback_from": res.fallback_from} if getattr(res, "fallback_from", None) else {})}


def fast_answer_events(svc: Services, root: Any, question: str, history: list[dict], t0: float,
                       trace_url: str | None) -> Iterator[ServerSentEvent]:
    """R7: the semantic cache, then the router, then the fast path (R3 search with BM25 in parallel, one answer call
    with a backup model) or the R5b agent. A new answer is stored in the cache for the next similar question.

    Follow-up questions (history) skip the cache: the same words can mean something else in another conversation."""
    import numpy as np

    from groundwork.cache import semantic

    with step(root, "embed-query", "embedding", input=question, model="bge-small-en-v1.5") as obs:
        qvec = np.asarray(svc.embed(question), dtype=np.float32)
        obs.update(output={"dimensions": int(qvec.shape[0])})
    # Router on/off answer differently (agent path or not), so their cached answers are kept apart.
    ns = semantic.namespace(os.environ.get("GIT_COMMIT", "unknown"), "fast" if svc.route else "fast-norouter",
                            gateway.resolve(ANSWERER))
    cache_rec: dict = {"enabled": svc.cache is not None and not history, "hit": False}
    if cache_rec["enabled"]:
        with step(root, "cache-lookup", "span", input=question,
                  metadata={"threshold": svc.cache.threshold}) as obs:
            try:
                hit, best = svc.cache.lookup(ns, qvec, question)
            except Exception as e:  # a cache outage must never fail the answer
                hit, best = None, None
                cache_rec["error"] = f"{type(e).__name__}"
                obs.update(level="WARNING", status_message=f"cache unavailable ({type(e).__name__})")
            cache_rec["best_similarity"] = round(best, 4) if best is not None else None
            obs.update(output={"hit": hit is not None, "best_similarity": cache_rec["best_similarity"],
                               **({"cached_question": hit.question} if hit else {})})
        if hit:
            yield from replay_cached(root, hit, t0, trace_url, cache_rec)
            return

    # Parallel nodes: the router call (~0.5-1.7 s on Groq, measured on the VM 2026-12-02) runs in a worker thread
    # while this thread runs the fast path's search (~0.25 s). If the router picks the agent, that search is
    # thrown away; if the router is slower than ROUTER_DEADLINE_S, the question takes the fast path.
    from groundwork.llm.router import Route

    if svc.route is None:  # R7b (FAST_ROUTER=off): no router call, no route step; the search starts at once
        with step(root, "retrieve-documents", "retriever", input=question,
                  metadata={**svc.config, "parallel": True}) as obs:
            hits, docs = svc.retrieve(question, obs, qvec=qvec, parallel=True)
            obs.update(output=[{"doc_id": h["doc_id"], "title": h["title"]} for h in hits])
        retrieve_s = time.perf_counter() - t0
        r = Route("fast", "router off: every question takes the fast path", None)
    else:
        route_obs = root.start_observation(name="route-question", as_type="generation", input=question,
                                           model=svc.fast_config.get("router", "").split("/", 1)[-1])
        box: dict = {}

        def run_router() -> None:
            try:
                box["route"] = svc.route(question)
            except Exception as e:  # router.route already turns call failures into the fast path; a backstop
                box["route"] = Route("fast", "router failed: fast path by default", None, type(e).__name__)

        router_started = time.perf_counter()
        router_thread = threading.Thread(target=run_router, name="router", daemon=True)
        router_thread.start()
        try:
            with step(root, "retrieve-documents", "retriever", input=question,
                      metadata={**svc.config, "parallel": True, "speculative": "runs while the router decides"}) as obs:
                hits, docs = svc.retrieve(question, obs, qvec=qvec, parallel=True)
                obs.update(output=[{"doc_id": h["doc_id"], "title": h["title"]} for h in hits])
            retrieve_s = time.perf_counter() - t0
        finally:
            router_thread.join(max(0.0, ROUTER_DEADLINE_S - (time.perf_counter() - router_started)))
            r = box.get("route") or Route("fast", f"router slower than {ROUTER_DEADLINE_S} s: fast path", None,
                                          "timeout")
            if r.path == "agent" and svc.agent is None:
                r.path, r.reason = "fast", "agent not enabled on this server: fast path"
            route_obs.update(output={"path": r.path, "reason": r.reason},
                             **({"usage_details": usage(r.llm),
                                 "cost_details": {"total": r.llm.cost_usd} if r.llm.cost_usd is not None else None}
                                if r.llm else {}),
                             **({"level": "WARNING", "status_message": r.reason,
                                 "metadata": {"router_error": r.error}} if r.error else {}))
            route_obs.end()
    route_rec = {"path": r.path, "reason": r.reason, "model": svc.fast_config.get("router"), "error": r.error,
                 "tokens": (r.llm.input_tokens + r.llm.output_tokens) if r.llm else 0,
                 "cost_usd": r.llm.cost_usd if r.llm else (0.0 if svc.route is None else None)}

    sources: list[dict] = []
    answer_parts: list[str] = []
    done: dict = {}
    if r.path == "agent":
        agent_events = agent_answer_events(svc, root, question, history, t0, trace_url)
        try:
            for ev in agent_events:
                if ev.event == "sources":
                    sources = ev.data["documents"]
                elif ev.event == "token":
                    answer_parts.append(ev.data["text"])
                if ev.event == "done":
                    done = dict(ev.data)
                else:
                    yield ev
        finally:
            agent_events.close()  # client gone: the agent's own cancel handling runs now
        answer_text = "".join(answer_parts)
    else:
        sources = hits
        yield ServerSentEvent(event="sources", data={"documents": hits, "retrieve_ms": ms(retrieve_s)})
        messages = build_messages(question, docs)
        call = svc.stream_model(messages, gateway.resolve(ANSWERER), True) if svc.stream_model else None
        res, first_s = yield from stream_answer(svc, root, messages, t0, "generate-answer",
                                                "answer.py SYSTEM_PROMPT (R0, no guardrails)", SYSTEM_PROMPT, call)
        answer_text = res.text
        cited = cited_ids(res.text, docs)
        timings = {"retrieve_ms": ms(retrieve_s), "ttft_ms": ms(first_s) if first_s is not None else None,
                   "total_ms": ms(time.perf_counter() - t0)}
        llm = llm_record(res)
        if r.llm:  # the router's call counts too: tokens and list-price cost per question
            llm = {**llm, "calls": llm["calls"] + 1, "input_tokens": llm["input_tokens"] + r.llm.input_tokens,
                   "output_tokens": llm["output_tokens"] + r.llm.output_tokens,
                   "cost_usd": (None if llm["cost_usd"] is None or r.llm.cost_usd is None
                                else llm["cost_usd"] + r.llm.cost_usd)}
        done = {"document_ids": cited, "timings": timings, "provider": provider_of(res.model), "llm": llm,
                "trace_url": trace_url}
        root.update(output={"answer": res.text, "document_ids": cited}, metadata={"timings": timings})
    if r.path == "agent" and r.llm and done.get("llm"):
        llm = done["llm"]
        done["llm"] = {**llm, "calls": llm["calls"] + 1, "input_tokens": llm["input_tokens"] + r.llm.input_tokens,
                       "output_tokens": llm["output_tokens"] + r.llm.output_tokens,
                       "cost_usd": (None if llm["cost_usd"] is None or r.llm.cost_usd is None
                                    else llm["cost_usd"] + r.llm.cost_usd)}

    if cache_rec["enabled"] and answer_text.strip() and done.get("document_ids") is not None:
        with step(root, "cache-store", "span", input=question) as obs:
            try:
                svc.cache.store(ns, question, qvec, {
                    "sources": sources, "answer": answer_text, "document_ids": done["document_ids"],
                    "path": r.path, "trace_url": trace_url, "timings": done.get("timings")})
                cache_rec["stored"] = True
            except Exception as e:
                cache_rec["stored"] = False
                obs.update(level="WARNING", status_message=f"cache store failed ({type(e).__name__})")
    root.update(metadata={"route": route_rec, "cache": cache_rec})
    yield ServerSentEvent(event="done", data={**done, "route": route_rec, "cache": cache_rec})


def replay_cached(root: Any, hit: Any, t0: float, trace_url: str | None, cache_rec: dict) -> Iterator[ServerSentEvent]:
    """A cache hit: the stored sources and answer, sent the same way as a fresh answer (sources, token, done)."""
    p = hit.payload
    yield ServerSentEvent(event="sources", data={"documents": p["sources"], "retrieve_ms": ms(time.perf_counter() - t0)})
    first_s = time.perf_counter() - t0
    yield ServerSentEvent(event="token", data={"text": p["answer"]})
    timings = {"retrieve_ms": None, "ttft_ms": ms(first_s), "total_ms": ms(time.perf_counter() - t0)}
    cache_rec.update(hit=True, similarity=round(hit.similarity, 4), cached_question=hit.question,
                     cached_at=hit.stored_at, original_trace_url=p.get("trace_url"), original_path=p.get("path"))
    root.update(output={"answer": p["answer"], "document_ids": p["document_ids"]},
                metadata={"timings": timings, "cache": cache_rec})
    yield ServerSentEvent(event="done", data={
        "document_ids": p["document_ids"], "timings": timings, "provider": "semantic cache (Redis)",
        "llm": {"model": None, "calls": 0, "input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0,
                "cost_usd": 0.0, "retries": 0},
        "route": {"path": "cache", "reason": "answered from the semantic cache", "model": None, "error": None,
                  "tokens": 0, "cost_usd": 0.0},
        "cache": cache_rec, "trace_url": trace_url})


def verify_step(svc: Services, root: Any, text: str, docs: list[dict], attempt: int) -> gv.Verdict:
    """The two checks as traced steps under one verify-answer step: check-quotes (code), judge-support (LLM)."""
    verifier = svc.guarded_config.get("verifier") or gv.VERIFIER
    with step(root, "verify-answer", "guardrail", input={"attempt": attempt},
              metadata={"verifier": verifier}) as vobs:
        with step(vobs, "check-quotes", "guardrail", input=text) as obs:
            v = gv.check_evidence(text, docs)
            obs.update(output=[{"doc_id": q.doc_id, "quote": q.text, "found": q.found, "reason": q.reason}
                               for q in v.quotes],
                       metadata={"sentences": len(v.units), "min_quote_words": gq.MIN_QUOTE_WORDS},
                       **({"level": "WARNING", "status_message": f"{len(v.bad_quotes)} quotes not found"}
                          if v.bad_quotes else {}))

        def judge(messages: list[dict]):
            with step(vobs, "judge-support", "generation", input=messages, model=verifier.split("/", 1)[-1]) as gen:
                res = svc.verify(messages)
                gen.update(output=res.text, usage_details=usage(res),
                           cost_details={"total": res.cost_usd} if res.cost_usd is not None else None,
                           metadata={"retries": res.retries, "latency_s": res.latency_s})
                return res

        gv.judge_support(v, judge)
        failing = [u.n for u in v.failing]
        status = ({"level": "WARNING", "status_message": f"verifier failed: {v.error}"} if v.error else
                  {"level": "WARNING", "status_message": f"sentences failed: {failing}"} if v.passed is False else {})
        vobs.update(output={"passed": v.passed, "refused": v.refused, "failing_sentences": failing,
                            "quotes_found": sum(q.found for q in v.quotes), "quotes": len(v.quotes)}, **status)
    return v


def guarded_answer_events(svc: Services, root: Any, question: str, t0: float,
                          trace_url: str | None) -> Iterator[ServerSentEvent]:
    """R6: the R3 search, an answer with exact quotes, the checks, one retry with feedback, then keep/prune/refuse."""
    hits, docs, retrieve_s = yield from retrieve_events(svc, root, question, t0)
    messages = build_messages(question, docs, GUARDED_SYSTEM_PROMPT)
    answers, verdicts, first_s = [], [], None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        label = "answer.py GUARDED_SYSTEM_PROMPT (R6)" + ("" if attempt == 1 else " + verifier feedback")
        res, fs = yield from stream_answer(svc, root, messages, t0,
                                           "generate-answer" if attempt == 1 else "retry-answer", label,
                                           GUARDED_SYSTEM_PROMPT)
        first_s = first_s if first_s is not None else fs
        answers.append(res)
        yield ServerSentEvent(event="checking", data={"attempt": attempt})  # the UI shows "Checking quotes"
        v = verify_step(svc, root, res.text, docs, attempt)
        verdicts.append(v)
        yield ServerSentEvent(event="verify", data={"attempt": attempt, **v.summary()})
        if v.passed is not False or attempt == MAX_ATTEMPTS:
            break
        yield ServerSentEvent(event="retract", data={"attempt": attempt, "reason": "evidence check failed"})
        messages = messages + [{"role": "assistant", "content": res.text},
                               {"role": "user", "content": gv.feedback(v)}]

    v = verdicts[-1]
    if v.passed is False:  # still failing after the retry: keep what is supported, or refuse
        supported = [u for u in v.units if u.verdict == "supported"]
        final, outcome = (gq.prune(v.body, v.units), "pruned") if supported else (gq.REFUSAL_TEXT, "refused")
    else:
        final, outcome = v.body, ("passed" if v.passed else "unverified")
    cited = cited_ids(final, docs)
    evidence = [{"doc_id": q.doc_id, "quote": q.text} for q in v.quotes if q.found and q.doc_id in cited]
    verifier_calls = [x.llm for x in verdicts if x.llm is not None]
    record = {
        "outcome": outcome,  # passed | pruned | refused | unverified
        "attempts": len(answers), "retried": len(answers) > 1,
        "passed_first": verdicts[0].passed, "passed_final": v.passed,
        "model_refused": v.refused,  # the answer itself says it cannot be answered from the documents
        "quotes": len(v.quotes), "quotes_found": sum(q.found for q in v.quotes),
        "sentences": len(v.units), "sentences_supported": sum(u.verdict == "supported" for u in v.units),
        "sentences_failed": len(v.failing), "sentences_removed": len(v.failing) if outcome == "pruned" else 0,
        "verifier_error": v.error,
        "verify_ms": round(sum(x.ms.get("quotes", 0) + x.ms.get("support", 0) for x in verdicts), 1),
        "verifier_calls": len(verifier_calls),
        "verifier_tokens": sum(x.input_tokens + x.output_tokens for x in verifier_calls),
        "verifier_cost_usd": (None if any(x.cost_usd is None for x in verifier_calls)
                              else sum(x.cost_usd for x in verifier_calls)),
    }
    total_s = time.perf_counter() - t0
    timings = {"retrieve_ms": ms(retrieve_s), "ttft_ms": ms(first_s) if first_s is not None else None,
               "total_ms": ms(total_s)}
    llm = {**llm_totals(answers + verifier_calls), "model": answers[-1].model}
    root.update(output={"answer": final, "document_ids": cited}, metadata={"timings": timings, "guardrails": record},
                **({"level": "WARNING", "status_message": f"guardrails outcome: {outcome}"}
                   if outcome != "passed" else {}))
    yield ServerSentEvent(event="done", data={
        "answer": final, "document_ids": cited, "evidence": evidence, "guardrails": record, "timings": timings,
        "provider": PROVIDER, "llm": llm, "trace_url": trace_url})


def llm_totals(results: list) -> dict:
    """Tokens and list-price cost over every model call of one question (cost None if any call has no price)."""
    costs = [r.cost_usd for r in results]
    return {"model": results[-1].model if results else None, "calls": len(results),
            "input_tokens": sum(r.input_tokens for r in results),
            "cached_input_tokens": sum(r.cached_input_tokens for r in results),
            "output_tokens": sum(r.output_tokens for r in results),
            "cost_usd": None if None in costs else sum(costs), "retries": sum(r.retries for r in results)}


def agent_answer_events(svc: Services, root: Any, question: str, history: list[dict], t0: float,
                        trace_url: str | None) -> Iterator[ServerSentEvent]:
    """R5: the LangGraph agent plans and runs its searches through the MCP tools, then streams the same answer
    prompt. The SSE contract is unchanged (sources, token..., done); done adds the agent's own record."""
    cancel = threading.Event()
    events = svc.agent(question, history, root, cancel)
    retrieve_s = first_s = None
    final: dict = {}
    try:
        for kind, value in events:
            if kind == "sources":
                retrieve_s = time.perf_counter() - t0
                yield ServerSentEvent(event="sources", data={"documents": value, "retrieve_ms": ms(retrieve_s)})
            elif kind == "token":
                if first_s is None:
                    first_s = time.perf_counter() - t0
                yield ServerSentEvent(event="token", data={"text": value})
            elif kind == "final":
                final = value
    except GeneratorExit:
        cancel.set()  # the draft step stops reading the model's stream at its next piece
        raise
    finally:
        events.close()  # ends the graph run and the MCP session (waits for the step that is running)
    total_s = time.perf_counter() - t0
    timings = {"retrieve_ms": ms(retrieve_s) if retrieve_s is not None else None,
               "ttft_ms": ms(first_s) if first_s is not None else None, "total_ms": ms(total_s)}
    record = {"standalone_question": final.get("standalone"), "searches": final.get("searches", []),
              "planning_rounds": final.get("rounds", 0), "llm_calls": final.get("llm_calls", 0),
              "stop_reason": final.get("stop_reason"), "notes": final.get("notes", [])}
    cited = final.get("document_ids", [])
    root.update(output={"answer": final.get("answer", ""), "document_ids": cited},
                metadata={"timings": timings, "agent": record})
    yield ServerSentEvent(event="done", data={
        "document_ids": cited, "timings": timings, "provider": PROVIDER, "llm": llm_totals(final.get("llm", [])),
        "agent": record, "trace_url": trace_url})


def limiter_from_env() -> RateLimiter:
    return RateLimiter(per_ip_per_hour=int(os.environ.get("RATE_LIMIT_PER_IP_HOUR", "10")),
                       per_day=int(os.environ.get("RATE_LIMIT_PER_DAY", "300")))


def cors_origins_from_env() -> list[str]:
    raw = os.environ.get("CORS_ORIGINS", "http://localhost:3000")
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


def create_app(services: Services | None = None, limiter: RateLimiter | None = None,
               cors_origins: list[str] | None = None) -> FastAPI:
    limiter = limiter or limiter_from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.svc = services or build_services()
        yield
        app.state.svc.close()

    app = FastAPI(title="Groundwork API", lifespan=lifespan)
    # The browser loads the UI from Vercel and calls this API on another domain, so it asks first (a CORS "preflight"
    # OPTIONS request). Only the listed origins get a yes. Exact origins, no "*": other sites can't use the quota.
    app.add_middleware(CORSMiddleware, allow_origins=cors_origins if cors_origins is not None else cors_origins_from_env(),
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"], expose_headers=["Retry-After"],
                       max_age=600)

    @app.get("/api/health")
    def health() -> dict:
        try:
            app.state.svc.health()
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"database unreachable ({type(e).__name__})")
        return {"status": "ok"}

    @app.get("/api/config")
    def config() -> dict:
        """What this server runs, so an eval run can save it next to its results (no secrets: settings only)."""
        svc = app.state.svc
        return {"default_pipeline": svc.default_pipeline, "commit": os.environ.get("GIT_COMMIT", "unknown"),
                "answerer": gateway.resolve(ANSWERER), "provider": PROVIDER,
                "pipelines": {"hybrid": svc.config, **({"guarded": svc.guarded_config} if svc.verify else {}),
                              **({"agent": svc.agent_config} if svc.agent else {}),
                              **({"fast": svc.fast_config} if svc.embed else {})},
                "r8_answerers": gateway.R8_ANSWERERS if svc.stream_model else []}

    def rate_limit(req: AskRequest, request: Request) -> None:
        """A dependency, so it runs before the response starts: the client gets a real HTTP 429, not a 200 stream
        with an error inside. It takes the body too, so FastAPI calls it only for a valid question (a 422 is not
        counted); `req` is otherwise unused.
        Behind Caddy, request.client is the visitor's IP: uvicorn reads X-Forwarded-For (backend/Dockerfile)."""
        rejected = limiter.check(request.client.host if request.client else "unknown")
        if rejected:
            raise HTTPException(status_code=429, detail=rejected.message,
                                headers={"Retry-After": str(rejected.retry_after_s)})

    def pipeline_available(req: AskRequest) -> None:
        """Before the rate limit, so a request this server can't serve does not use up the allowance."""
        if req.pipeline == "agent" and app.state.svc.agent is None:
            raise HTTPException(status_code=400, detail="The agent pipeline is not enabled on this server.")
        if req.pipeline == "guarded" and app.state.svc.verify is None:
            raise HTTPException(status_code=400, detail="The guarded pipeline is not enabled on this server.")
        if req.pipeline == "fast" and app.state.svc.embed is None:  # the router is optional (FAST_ROUTER)
            raise HTTPException(status_code=400, detail="The fast pipeline is not enabled on this server.")
        if req.answerer is not None:
            if (req.pipeline or app.state.svc.default_pipeline) != "hybrid":
                raise HTTPException(status_code=400, detail="answerer can only be chosen with the hybrid pipeline.")
            if app.state.svc.stream_model is None or req.answerer not in gateway.R8_ANSWERERS:
                raise HTTPException(status_code=400, detail="This answer model is not offered by this server.")

    # FastAPI sends keep-alive comments while we wait; drive_in_thread keeps blocking work off the event loop.
    @app.post("/api/ask", response_class=EventSourceResponse)
    async def ask(req: AskRequest, _p: Annotated[None, Depends(pipeline_available)],
                  _: Annotated[None, Depends(rate_limit)]) -> AsyncIterator[ServerSentEvent]:
        history = [t.model_dump() for t in req.history]
        async for event in drive_in_thread(answer_events(app.state.svc, req.question, history, req.pipeline,
                                                         req.answerer)):
            yield event

    return app


_END = object()


async def drive_in_thread(gen: Iterator) -> AsyncIterator:
    """Run a blocking generator one step at a time in a worker thread and hand its items to async code.

    Why not let FastAPI iterate a plain `def` generator: when the client disconnects, FastAPI cancels the task
    reading the stream, and a sync generator is then left paused, never closed, so its trace is never ended or sent
    (seen on the VM 2026-11-29: the cut-off request's trace had only its retrieval steps). Here the cancellation
    arrives at our `await`, and `finally` closes the generator: its GeneratorExit handler marks the trace
    "client disconnected" and every step is ended. The step running at that moment finishes first (anyio waits
    for the thread), so close() never hits a generator that is still executing.
    Day 8: close() itself runs in a worker thread, shielded from the cancellation. Closing the agent waits for the
    graph step that is running (measured: LangGraph's stream close blocks until the node returns, e.g. a planner
    call); on the event loop that would freeze every other request for that time."""
    try:
        while True:
            item = await anyio.to_thread.run_sync(next, gen, _END)
            if item is _END:
                return
            yield item
    finally:
        with anyio.CancelScope(shield=True):
            await anyio.to_thread.run_sync(gen.close)


app = create_app()
