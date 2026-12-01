# Groundwork

**Evidence-first answers over 511,962 enterprise documents.** Ask about a company's Slack threads, emails, tickets,
docs, CRM notes and meeting transcripts. You get a streamed answer in which every claim cites the document it came
from, together with the evidence, the latency and cost of that answer, and a public trace of every step.

[![Live demo](https://img.shields.io/badge/live_demo-groundwork--six--omega.vercel.app-2563eb?style=flat-square)](https://groundwork-six-omega.vercel.app)
[![Example trace](https://img.shields.io/badge/example_trace-Langfuse-111827?style=flat-square)](https://cloud.langfuse.com/project/cmwoaiscl015aad0eqffup0dt/traces/555bf4b092540acdabbb8233e1ba3b32)
![Postgres + pgvector](https://img.shields.io/badge/Postgres_18-pgvector_%2B_BM25-336791?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE_streaming-009688?style=flat-square)
![Next.js](https://img.shields.io/badge/Next.js_16-Vercel-000000?style=flat-square)
![Benchmark](https://img.shields.io/badge/EnterpriseRAG--Bench-512K_docs-7c3aed?style=flat-square)

<a href="https://groundwork-six-omega.vercel.app"><img src="docs/images/answer.png" alt="Groundwork answering a question: a cited answer in the middle, the evidence cards on the right, retrieval time, time to first token, total time, tokens and cost under the answer" width="100%"></a>

<sub>A real answer from the live site (screenshot, not a benchmark run). Citation 1 is selected, so its evidence card
is highlighted on the right. The measured numbers are in <a href="#results">Results</a>.</sub>

---

## Why it's built this way

- **Measured, not demoed.** The data is a public benchmark with 500 questions and known answers. Each version of the
  system is scored on the same fixed slice of 100 questions, and every number below comes from a saved run in
  [`results/`](results/).
- **One change at a time.** The system is built as a ladder of rungs (R0, R1, …). Each rung changes exactly one
  thing, so every gain or loss has a clear cause.
- **Production, not a notebook.** It runs on a cloud VM behind HTTPS, with streaming, rate limits, a healthcheck
  and a trace for every request.

## What you can do in the demo

| | |
| --- | --- |
| **Cited answers, streamed** | Answers arrive token by token. Every claim carries a numbered citation that links to an evidence card. |
| **Evidence you can check** | Each card shows the source (Slack, Gmail, Jira, …), a quote from the best-matching passage, and the document's rank in keyword and vector search. |
| **Refusal over guessing** | If the retrieved documents don't hold the answer, it says so. |
| **Cost and speed per answer** | Retrieval time, time to first token, total time, tokens in and out, list-price cost, model and provider. |
| **A public trace** | "View trace" opens the [Langfuse trace](https://cloud.langfuse.com/project/cmwoaiscl015aad0eqffup0dt/traces/555bf4b092540acdabbb8233e1ba3b32) with the timing, tokens and cost of every step. No login needed. |
| **Conversations** | Questions in one chat stay in one thread. Click any question to see its evidence. Works on mobile. |

The documents belong to a fictional AI-infrastructure company, so ask about its customers, incidents and projects.
The home page has example questions.

## Results

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/recall-by-rung-dark.svg">
  <img src="docs/images/recall-by-rung-light.svg" alt="Bar chart of retrieval recall at 10 by rung: R0 BM25 0.656, R1 vector only 0.413, R2 vector only with source-aware chunks 0.413, R3 hybrid with RRF 0.670 (live), R4 with reranker 0.717 (too slow to serve on CPU)" width="760">
</picture>

Recall@10 is the share of the expected documents that appear in the top 10 results. Latency is the median (p50)
and 95th-percentile (p95) search time per question, measured on the Oracle VM. It covers retrieval only, with no
model call. The laptop row is marked.

| Rung | Change | Recall@10 | p50 / p95 search | Run |
| --- | --- | --- | --- | --- |
| R0 | BM25 keyword baseline (SQLite FTS5) | 0.656 | 1,813 / 3,901 ms (laptop) | [run](results/R0-bm25-retrieval__20261122-015512) |
| R1 | Vector only, fixed 400-token chunks (HNSW) | 0.413 | 109.5 / 158.7 ms | [run](results/R1-vector-fixed-efc200-retrieval__20261125-070817) |
| R2 | Vector only, source-aware chunks | 0.413 | 65.3 / 94.8 ms | [run](results/R2-vector-source-retrieval__20261128-062653) |
| **R3** | **Hybrid BM25 + vector, RRF (live)** | **0.670** | **126.9 / 195.0 ms** | [run](results/R3-hybrid-fixed-retrieval__20261125-093617) |
| R4 | + cross-encoder reranker (bge-reranker-v2-m3, int8) | 0.717 | 44,156 / 44,621 ms | [run](results/R4-rerank-bge-reranker-v2-m3-int8-c50-retrieval__20261129-082233) |

**End-to-end answers (R0):** overall 0.580, correctness 0.660, completeness 0.632
([run](results/R0-bm25__20261123-074058)). These are scored by our own judge: gpt-oss-120b using the benchmark's
published judge prompts. The official score will come from the
[Onyx leaderboard](https://huggingface.co/spaces/onyx-dot-app/EnterpriseRAG-Bench-Leaderboard).

### What the numbers say

- **Keyword search beats vector-only search here (0.656 vs 0.413).** Enterprise questions are full of exact names,
  customers and ticket IDs. BM25 matches those words exactly, while a small 384-dimension embedding model blurs them.
  Exact (brute-force) vector search reaches only 0.477
  ([run](results/R1-vector-fixed-exact-retrieval__20261125-061149)), so the approximate index is not the main cause.
- **Source-aware chunking tied fixed chunking (0.413 vs 0.413).** Fixed chunks are simpler, so later rungs use them.
- **Hybrid search is level with BM25 inside Postgres** (0.670 vs 0.679,
  [run](results/R3-bm25-pg-retrieval__20261125-093614)). Fusion doesn't help yet because the vector list is the weak
  half.
- **The reranker adds 4.7 points, but costs 44 s per question on a 4-core ARM CPU**, so the live demo serves R3. A
  fast reranker that fits a 2-second budget (ms-marco-MiniLM, int8) scored 0.659, below R3, and was rejected
  ([run](results/R4-rerank-ms-marco-MiniLM-L6-v2-int8-c30-retrieval__20261129-144826)).

Every run, including the tuning runs, is in [`results/leaderboard.md`](results/leaderboard.md).

## How it works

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

<table>
  <tr>
    <td width="62%"><img src="docs/images/thread.png" alt="A conversation: the end of answer 1 with its run statistics, then follow-up question 2 and its cited answer"></td>
    <td width="38%"><img src="docs/images/trace.png" alt="Public Langfuse trace: answer-question 2.30 s with retrieve-documents 0.13 s (embed-query, search-bm25, search-vector, fuse-rrf, fetch-documents, select-snippets) and generate-answer 2.17 s"></td>
  </tr>
  <tr>
    <td><sub>A follow-up question in the same conversation, each answer with its own citations and run statistics.</sub></td>
    <td><sub>The public trace of an answer: every step, timed.</sub></td>
  </tr>
</table>

## Engineering details

- **Database:** Postgres 18 + pgvector 0.8.7 (HNSW m 16, ef_construction 200) + ParadeDB pg_search 0.27.1 (real
  BM25), in Docker on an Oracle Cloud Always Free VM (4 ARM cores, 24 GB). It listens on localhost only.
- **Embeddings:** BAAI/bge-small-en-v1.5. 2 million chunks were embedded once on a free Kaggle T4 GPU. Queries are
  encoded on the VM with the official ONNX model and onnxruntime (no PyTorch at query time).
- **API:** FastAPI with Server-Sent Events. Per-visitor and site-wide rate limits (HTTP 429 with Retry-After), strict
  CORS, a Docker healthcheck. It sits behind Caddy with automatic Let's Encrypt HTTPS.
- **Model gateway:** LiteLLM. Code asks for a role (answerer, judge) and `configs/models.yaml` maps roles to models, so
  switching provider is a one-line change.
- **Observability:** one Langfuse trace per question, tagged with the git commit that answered it.
- **Frontend:** Next.js 16 + Tailwind 4 on Vercel, with its own small SSE parser (POST streaming, which the
  browser's EventSource can't do). Tested with Node's built-in test runner.

## Roadmap

| Rung | Change | Status |
| --- | --- | --- |
| R0–R4 | Keyword, vector, chunking, hybrid, reranker | Done, measured |
| R5 | LangGraph agent: route, plan, retrieve via MCP tools within a budget, draft, verify; follow-up memory | Next |
| R6 | Guardrails: code-checked quotes, an LLM support judge, refusals, conflicting sources | Planned |
| R7 | Speed and cost: semantic cache, parallel steps, small router model | Planned |
| R8 | Model comparison (accuracy, latency, cost), full 500-question run, Onyx leaderboard submission | Planned |

## Repository layout

```
backend/groundwork/   ingest (chunking, loading), retrieval (BM25, vector, hybrid, rerank, snippets),
                      llm (gateway, answer), api (FastAPI app, rate limits), observability (Langfuse)
backend/tests/        API, rate limiter and snippet tests (fake search and model; no database needed)
evals/                fixed dev slice, retrieval and answer eval runners, judge
results/              one folder per run: command, config, prompts, metrics, per-question results, summary
infra/                docker-compose (db, backend, caddy), Postgres image, Caddyfile
frontend/             Next.js evidence UI
notebooks/            Kaggle and Colab embedding jobs
docs/                 decisions log, progress log, command cheat sheet, README images
```

## Evaluation rules

- A fixed 100-question dev slice ([`evals/dev_slice_100.json`](evals/dev_slice_100.json)) that never changes, for
  daily runs. The full 500 questions are for milestones.
- One change per rung. Weights and depths are not tuned on the slice we score on.
- Each run is saved in its own folder with its command, config and prompts, and is never overwritten.
- Latency is measured on the production VM with a warm cache, and the machine is written next to every number.
- The benchmark's questions are never used for training (the dataset carries a canary string).

## Data and license

Documents and questions come from [EnterpriseRAG-Bench](https://github.com/onyx-dot-app/EnterpriseRAG-Bench) by
Onyx, released under the MIT license. All company, customer and people names in the demo are fictional benchmark
content.
