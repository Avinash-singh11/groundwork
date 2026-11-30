"""Groundwork API: answers a question over the 512K documents and streams the answer with Server-Sent Events (SSE).

  POST /api/ask      {"question": "..."}  ->  text/event-stream of events:
      sources  the 10 retrieved documents (id, source, title, BM25 rank, vector rank, snippet = ~300-character
               quote from the doc's best-matching chunk), sent before any answer text
      token    one piece of answer text, as the model writes it
      done     cited doc ids, timings (retrieve, TTFT, total), tokens, list-price cost, Langfuse trace link
      error    a short message; the stream then ends
  GET  /api/health   database reachable -> {"status": "ok"}

Public-link protection (Day 7): /api/ask answers HTTP 429 + Retry-After past RATE_LIMIT_PER_IP_HOUR (default 10) or
RATE_LIMIT_PER_DAY (default 300; 0 turns a limit off), see ratelimit.py. CORS allows only the origins in
CORS_ORIGINS (comma-separated; default http://localhost:3000), so other websites can't call the API from a browser.

Live configuration (decision 2026-11-29): R3 hybrid-fixed retrieval with no reranker, plus the R0 answer prompt.
Guardrails (R6), the semantic cache (R7) and the agent (R5) are later rungs and are not here yet.

Run on the VM (inside infra/): docker compose up -d --build backend
Tests on the laptop (fake search and model, no database): python -I -m pytest backend/tests
"""
import os
import time
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Any

import anyio
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, StringConstraints

from groundwork.llm import gateway
from groundwork.api.ratelimit import RateLimiter
from groundwork.llm.answer import SYSTEM_PROMPT, build_messages, cited_ids
from groundwork.observability.tracing import make_client, step

K = 10  # documents given to the answer model (same as the R0 answer run)
STRATEGY = "fixed"  # decision 2026-11-28: fixed chunks for all later rungs
ANSWERER = "answerer"  # role in configs/models.yaml
PROVIDER = "Google AI Studio, free tier"  # written next to every latency number


class AskRequest(BaseModel):
    # Checked before streaming starts, so a bad request gets HTTP 422 instead of a broken stream.
    # Whitespace is stripped first, so "   " counts as empty.
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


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
        configure=register_vector, min_size=1, max_size=4, open=True)
    enc = vector.Encoder()
    # ef_search 250 = what vector.search picks for depth 50 x 5 chunks per doc; the same as the official R3 run.
    config = {"retriever": f"hybrid-{STRATEGY}", "k": K, "depth_per_list": hybrid.DEPTH, "rrf_k": hybrid.RRF_K,
              "ef_search": 250, "reranker": None, "embedding_model": vector.MODEL_REPO}

    def retrieve(question: str, parent: Any) -> tuple[list[dict], list[dict]]:
        with pool.connection() as conn:  # held only for retrieval, released before the model call
            with step(parent, "embed-query", "embedding", input=question, model="bge-small-en-v1.5") as obs:
                qvec = enc.encode_query(question)
                obs.update(output={"dimensions": int(qvec.shape[0])})
            with step(parent, "search-bm25", "retriever", input=question) as obs:
                kw = bm25_pg.search(conn, question, k=hybrid.DEPTH)
                obs.update(output=[{"rank": i, "doc_id": h["doc_id"], "title": h["title"]} for i, h in enumerate(kw, 1)],
                           metadata={"index": "docs BM25 (pg_search)", "depth": hybrid.DEPTH})
            with step(parent, "search-vector", "retriever", input=question) as obs:
                vec = vector.search(conn, enc, question, k=hybrid.DEPTH, strategy=STRATEGY, ef_search=250, qvec=qvec)
                obs.update(output=[{"rank": i, "doc_id": h["doc_id"], "title": h["title"]} for i, h in enumerate(vec, 1)],
                           metadata={"index": f"chunks_{STRATEGY} HNSW (pgvector)", "depth": hybrid.DEPTH,
                                     "ef_search": 250})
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

    return Services(langfuse=lf, retrieve=retrieve, stream=lambda msgs: gateway.Stream(ANSWERER, msgs),
                    trace_url=lambda tid: lf.get_trace_url(trace_id=tid), health=health, config=config, close=close)


def ms(seconds: float) -> float:
    return round(seconds * 1000, 1)


def answer_events(svc: Services, question: str) -> Iterator[ServerSentEvent]:
    """One question -> the SSE events, with one Langfuse trace around the whole request."""
    t0 = time.perf_counter()
    root = svc.langfuse.start_observation(
        name="answer-question", as_type="span", input=question,
        metadata={**svc.config, "answerer": gateway.resolve(ANSWERER), "provider": PROVIDER,
                  "commit": os.environ.get("GIT_COMMIT", "unknown")})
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
        with step(root, "retrieve-documents", "retriever", input=question, metadata=svc.config) as obs:
            hits, docs = svc.retrieve(question, obs)
            obs.update(output=[{"doc_id": h["doc_id"], "title": h["title"]} for h in hits])
        retrieve_s = time.perf_counter() - t0
        yield ServerSentEvent(event="sources", data={"documents": hits, "retrieve_ms": ms(retrieve_s)})

        messages = build_messages(question, docs)
        call = svc.stream(messages)
        model_name = call.model_id.split("/", 1)[-1]  # "gemini/gemini-3.5-flash-lite" -> model name Langfuse shows
        with step(root, "generate-answer", "generation", input=messages, model=model_name,
                  metadata={"provider": PROVIDER, "litellm_model": call.model_id,
                            "prompt": "answer.py SYSTEM_PROMPT (R0, no guardrails)",
                            "system_prompt_chars": len(SYSTEM_PROMPT)}) as gen:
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
            gen.update(output=res.text, completion_start_time=call.first_token_at,
                       # Langfuse buckets must not overlap: "input" = uncached input only.
                       usage_details={"input": res.input_tokens - res.cached_input_tokens,
                                      "input_cached_tokens": res.cached_input_tokens, "output": res.output_tokens},
                       cost_details={"total": res.cost_usd} if res.cost_usd is not None else None,
                       metadata={"retries": res.retries, "model_ttft_ms": ms(call.ttft_s or 0)})

        cited = cited_ids(res.text, docs)
        total_s = time.perf_counter() - t0
        timings = {"retrieve_ms": ms(retrieve_s), "ttft_ms": ms(first_s) if first_s is not None else None,
                   "total_ms": ms(total_s)}
        root.update(output={"answer": res.text, "document_ids": cited}, metadata={"timings": timings})
        yield ServerSentEvent(event="done", data={
            "document_ids": cited, "timings": timings, "provider": PROVIDER,
            "llm": {"model": res.model, "input_tokens": res.input_tokens,
                    "cached_input_tokens": res.cached_input_tokens, "output_tokens": res.output_tokens,
                    "cost_usd": res.cost_usd, "retries": res.retries},
            "trace_url": trace_url})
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

    def rate_limit(req: AskRequest, request: Request) -> None:
        """A dependency, so it runs before the response starts: the client gets a real HTTP 429, not a 200 stream
        with an error inside. It takes the body too, so FastAPI calls it only for a valid question (a 422 is not
        counted); `req` is otherwise unused.
        Behind Caddy, request.client is the visitor's IP: uvicorn reads X-Forwarded-For (backend/Dockerfile)."""
        rejected = limiter.check(request.client.host if request.client else "unknown")
        if rejected:
            raise HTTPException(status_code=429, detail=rejected.message,
                                headers={"Retry-After": str(rejected.retry_after_s)})

    # FastAPI sends keep-alive comments while we wait; drive_in_thread keeps blocking work off the event loop.
    @app.post("/api/ask", response_class=EventSourceResponse)
    async def ask(req: AskRequest, _: Annotated[None, Depends(rate_limit)]) -> AsyncIterator[ServerSentEvent]:
        async for event in drive_in_thread(answer_events(app.state.svc, req.question)):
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
    for the thread), so close() never hits a generator that is still executing."""
    try:
        while True:
            item = await anyio.to_thread.run_sync(next, gen, _END)
            if item is _END:
                return
            yield item
    finally:
        gen.close()


app = create_app()
