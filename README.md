# Groundwork

**An evidence-first knowledge agent over 511,962 enterprise documents.** Ask a question about a company's Slack
threads, emails, tickets, docs, CRM notes and meeting transcripts. You get an answer in which every claim cites the
document it came from, along with the sources, the latency and cost of that answer, and a full trace of how it was
produced.

**Live demo: [groundwork-six-omega.vercel.app](https://groundwork-six-omega.vercel.app)**
· API: `https://groundwork-rag.duckdns.org` · Data: [EnterpriseRAG-Bench](https://github.com/onyx-dot-app/EnterpriseRAG-Bench) (Onyx, MIT)

Groundwork is built as a measured ladder. Each rung changes exactly one thing, and each change is scored on the same
fixed 100-question slice. Every number in this README comes from a run folder in [`results/`](results/).

---

## What you see in the demo

- **A streamed answer with numbered citations.** Each citation links to an evidence card that shows the source
  (Slack, Gmail, Jira and so on), a quote from the best-matching passage, and where the document ranked in keyword
  and vector search.
- **Refusal instead of guessing.** If the retrieved documents don't contain the answer, it says so.
- **Run statistics for every answer:** retrieval time, time to first token, total time, tokens in and out, list-price
  cost, and the model and provider.
- **A public trace for every answer** (Langfuse). It shows each step (query embedding, BM25 search, vector search,
  fusion, document fetch, generation) with its inputs, outputs and timings.
- **Conversations:** questions asked in one chat stay in one thread. Click any question to see its evidence.

The documents belong to a fictional AI-infrastructure company from a public benchmark. Ask about its customers,
incidents and projects. The home page has example questions.

## Architecture (live today)

```mermaid
flowchart LR
  U[Browser] -->|HTTPS| V[Next.js UI on Vercel]
  U -->|HTTPS + SSE| C[Caddy: TLS, reverse proxy]
  subgraph VM [Oracle Cloud VM, 4 ARM cores, Docker Compose]
    C --> A[FastAPI: /api/ask, rate limits, CORS]
    A --> E[bge-small query encoder, ONNX on CPU]
    A --> P[(Postgres 18: pgvector HNSW + pg_search BM25)]
    A --> G[LiteLLM gateway]
  end
  G --> M[Gemini 3.5 Flash-Lite]
  A -.->|one trace per question| L[Langfuse]
```

One question works like this:

1. The question is embedded.
2. **BM25** (keyword ranking that rewards rare, exact words like names and ticket IDs) and **vector search** (meaning
   similarity over 2,030,941 chunks of 400 tokens) each return their top 50.
3. **Reciprocal Rank Fusion** merges the two lists by rank.
4. The top 10 documents go to the model with a grounded-answer prompt.
5. The answer streams back as Server-Sent Events: sources first, then tokens, then a `done` event with timings, cost
   and the trace link.

## Results so far (fixed dev slice of 100 questions)

Recall@10 is the share of the expected documents that appear in the top 10 results. The p50 and p95 latencies are
the median and 95th-percentile search time per question, measured on the Oracle VM. They cover retrieval only (no
model call). The laptop row is marked.

| Rung | Change | Recall@10 | p50 / p95 search | Run folder |
| --- | --- | --- | --- | --- |
| R0 | BM25 keyword baseline (SQLite FTS5) | 0.656 | 1,813 / 3,901 ms (laptop) | [R0-bm25-retrieval](results/R0-bm25-retrieval__20261122-015512) |
| R1 | Vector only, fixed 400-token chunks (HNSW) | 0.413 | 109.5 / 158.7 ms | [R1-vector-fixed-efc200](results/R1-vector-fixed-efc200-retrieval__20261125-070817) |
| R2 | Vector only, source-aware chunks | 0.413 | 65.3 / 94.8 ms | [R2-vector-source](results/R2-vector-source-retrieval__20261128-062653) |
| R3 | **Hybrid BM25 + vector, RRF (live)** | **0.670** | **126.9 / 195.0 ms** | [R3-hybrid-fixed](results/R3-hybrid-fixed-retrieval__20261125-093617) |
| R4 | + cross-encoder reranker (bge-reranker-v2-m3, int8) | 0.717 | 44,156 / 44,621 ms | [R4-rerank-v2-m3-int8](results/R4-rerank-bge-reranker-v2-m3-int8-c50-retrieval__20261129-082233) |

**End-to-end answers (R0):** overall 0.580, correctness 0.660, completeness 0.632
([R0-bm25](results/R0-bm25__20261123-074058)). These are scored by our own judge: gpt-oss-120b using the benchmark's
published judge prompts. The official score will come from the
[Onyx leaderboard](https://huggingface.co/spaces/onyx-dot-app/EnterpriseRAG-Bench-Leaderboard).

**What the numbers say:**

- **Keyword search beats vector-only search here (0.656 vs 0.413).** Enterprise questions are full of exact names,
  customers and ticket IDs. BM25 matches those words exactly, while a small 384-dimension embedding model blurs them.
  Exact (brute-force) vector search reaches only 0.477
  ([R1-vector-fixed-exact](results/R1-vector-fixed-exact-retrieval__20261125-061149)), so the approximate index is not
  the main cause.
- **Source-aware chunking tied fixed chunking (0.413 vs 0.413).** Fixed chunks are simpler, so later rungs use them.
- **Hybrid search is level with BM25 inside Postgres** (0.670 vs 0.679,
  [R3-bm25-pg](results/R3-bm25-pg-retrieval__20261125-093614)). Fusion doesn't help yet because the vector list is
  the weak half.
- **The reranker adds 4.7 points, but costs 44 s per question on a 4-core ARM CPU.** The live demo therefore serves
  R3. A fast reranker that fits a 2-second budget (ms-marco-MiniLM, int8) scored 0.659, below R3, so it was rejected
  ([run](results/R4-rerank-ms-marco-MiniLM-L6-v2-int8-c30-retrieval__20261129-144826)).

The full table of every run, including the tuning runs, is in [`results/leaderboard.md`](results/leaderboard.md).

## What's next (planned rungs, not built yet)

| Rung | Change |
| --- | --- |
| R5 | LangGraph agent (route, plan, retrieve via MCP tools within a budget, draft, verify), with follow-up memory |
| R6 | Guardrails: code-checked quotes, an LLM support judge, refusals, conflicting sources |
| R7 | Speed and cost: semantic cache, parallel steps, small router model |
| R8 | Model comparison (accuracy, latency, cost), the full 500-question run, Onyx leaderboard submission |

## Production details

- **Database:** Postgres 18 + pgvector 0.8.7 (HNSW m 16, ef_construction 200) + ParadeDB pg_search 0.27.1 (real
  BM25), in Docker on an Oracle Cloud Always Free VM (4 ARM cores, 24 GB). Bound to localhost only.
- **Embeddings:** BAAI/bge-small-en-v1.5. Documents were embedded on a free Kaggle T4 GPU. Queries are encoded on the
  VM with the official ONNX model and onnxruntime (no PyTorch at query time).
- **API:** FastAPI with Server-Sent Events streaming. Per-visitor and site-wide rate limits (HTTP 429 with
  Retry-After), strict CORS, Docker healthcheck. Behind Caddy with automatic Let's Encrypt HTTPS.
- **Model gateway:** LiteLLM. Code asks for a role (answerer, judge) and `configs/models.yaml` maps roles to models, so
  switching provider is a one-line change.
- **Observability:** one Langfuse trace per question, tagged with the git commit that answered it.
- **Frontend:** Next.js 16 + Tailwind 4 on Vercel, with its own small SSE parser (POST streaming, which the
  browser's EventSource can't do).

## Repository layout

```
backend/groundwork/   ingest (chunking, loading), retrieval (BM25, vector, hybrid, rerank), llm (gateway, answer),
                      api (FastAPI app, rate limits), observability (Langfuse)
backend/tests/        API, rate limiter and snippet tests (fake search and model; no database needed)
evals/                fixed dev slice, retrieval and answer eval runners, judge
results/              one folder per run: command, config, prompts, metrics, per-question results, summary
infra/                docker-compose (db, backend, caddy), Postgres image, Caddyfile
frontend/             Next.js evidence UI
notebooks/            Kaggle and Colab embedding jobs
docs/                 decisions log, progress log, command cheat sheet
```

## Evaluation rules

- A fixed 100-question dev slice ([`evals/dev_slice_100.json`](evals/dev_slice_100.json)) that never changes, for
  daily runs. The full 500 questions are for milestones.
- One change per rung. Weights and depths are not tuned on the slice we score on.
- Each run is saved in its own folder with its command, config and prompts, and is never overwritten.
- Latency is measured on the production VM with a warm cache, and the machine is written next to every number.
- The benchmark's questions are never used for training (the dataset carries a canary string).

## Data and license

Documents and questions come from **EnterpriseRAG-Bench** by Onyx, released under the MIT license. All company,
customer and people names in the demo are fictional benchmark content.
