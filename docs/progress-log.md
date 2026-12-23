# Progress log

Newest entry at the top. One entry per session, written by `/wrap`. 15 lines or fewer per entry.
Numbers only from saved runs in `results/` (write the run folder next to each number).

---

## 2026-12-24 - Day 11/12: full 500 run stopped by the judge's credit (402), resumed on a new free key

- Done: the full 500 run FAILED 2026-12-22 10:30 UTC at 319/500: Cerebras "Payment required" (trial credit used up; 402
  is exit 1, so no auto-resume). Owner made a new Cerebras key ($5 free signup credit, expires 2027-01-23, auto-recharge
  off); tested from the laptop (HTTP 200, gpt-oss-120b, 1M tokens/day, 150 req/h). Added queue job `resume <run-id>`;
  dry-run with fake docker/curl OK (RESUME, 2 pauses, DONE, SKIP). Committed (f2c4d3c), .env copied to the VM, VM
  rebooted and pulled, run resumed 21:54 UTC: 320/500 judged with the new key.
- Files: infra/eval_queue.sh, infra/queue-full500-resume.txt (new); docs from the previous wrap committed (1ff77ee).
- Numbers: none from finished runs (full 500 in progress, results/R3-hybrid-fixed-full500__20261221-224036).
- Problems: the credit risk was flagged but the balance was never checked before the start. Estimates: first part ran
  ~27 questions/hour; the remaining 181 need ~0.85M judge tokens (~$0.38 list price), finish ~12-24 05:00 UTC.
- Waiting on owner: DuckDNS token; Vercel env retype.
- Next step: on the VM `tail -n 3 ~/eval-queue.status; tail -n 1 ~/eval-queue.log`; at DONE + QUEUE END scp the folder,
  check the score, regenerate leaderboard + /results, prepare the Onyx submission. Day 12 laptop work on "go".

## 2026-12-22 - Day 11 (R7b result): gate failed on latency, hybrid stays; full 500 run started on the VM

- Done: R7b finished 21:57 UTC (QUEUE END), copied, leaderboard regenerated, committed (42bfa7c). Gate check: quality
  passed, p50 failed -> PIPELINE stays hybrid. eval_queue.sh: RESUME_WAIT_S / MAX_RESUMES overridable by env; new
  infra/queue-full500.txt (af8b733). VM pulled to af8b733; full 500 run started 22:40 UTC with MAX_RESUMES=200 (1/500 OK).
- Files: infra/eval_queue.sh, infra/queue-full500.txt (new), results/R7b-fast-norouter__20261221-124307, results/leaderboard.md.
- Numbers: R7b 0.592 / correct 0.670 / complete 0.660, p50/p95 3116/10551 ms, TTFT p50 1800, $0.00572/q
  (results/R7b-fast-norouter__20261221-124307) vs R3 0.607, 1772/4608 ms. 7 better / 10 worse per question (noise).
  Same search (127 vs 135 ms) and prompt (17,221 tokens in); the extra time is inside the Gemini call (TTFT minus search
  1649 vs 1228 ms; 3.1 vs 2.0 ms per output token) = provider slower that day, likely; not proven (R3 timed 12-01).
- Problems: the judge's 150 req/hour limit paused R7b 10 times (~9 h for 100 questions). Full 500 needs ~2.35M judge
  tokens (estimate from R7b: 4,709/question) = ~2.5 days of the 1M/day cap -> finishes ~12-24 UTC, tight vs the trial
  end. A same-day R3 vs R7b latency re-check was skipped: the R7b answers are cached (would hit) and it costs judge tokens.
- Waiting on owner: Cerebras balance (full run judge ~$1.06 at list price, estimate); DuckDNS token; Vercel env retype.
- Next step: on the VM `tail -n 3 ~/eval-queue.status; tail -n 1 ~/eval-queue.log`. Meanwhile Day 12 on the laptop
  (R8 table, export_results.py -> /results) on "go". At QUEUE END scp results/R3-hybrid-fixed-full500__* and check it.

## 2026-12-21 - Day 11 (R7 results): queue finished, R7-fast below R3, R7b (router off) built and running

- Done: eval queue ended 07:51 UTC; 6 run folders copied to the laptop and committed (6b19017), leaderboard regenerated.
  R7-fast compared with R3 per question. Built R7b: env FAST_ROUTER=off = fast pipeline without the router (R3 search,
  semantic cache, backup answerer); fixed the API refusing `fast` when no router exists. Deployed 98837cc on the VM
  (FAST_ROUTER=off in infra/.env, PIPELINE still hybrid); R7b dev 100 started 12:43 UTC via infra/queue-r7b.txt.
- Files: backend/groundwork/api/main.py, backend/tests/test_fast.py, infra/docker-compose.yml, infra/queue-r7b.txt (new).
- Numbers: R7-fast 0.579 / correct 0.670, p50/p95 2883/8984 ms, TTFT p50 2112, 2.12 LLM calls, $0.00583/q
  (results/R7-fast__20261220-162452) vs R3 0.607, 1772/4608 ms. Paths fast 88 (0.610) / agent 12 (0.349; R3 0.391 on the
  same 12). Cache hit p50 47.6 ms vs 3461 ms, 20/20 hits (results/cache-check-replay__20261220-204030); threshold check
  0 false hits, rewordings 86.7% hit at 0.92 (results/cache-check-threshold__20261220-162446). R3 golden 0.746
  (results/R3-hybrid-fixed-golden__20261220-204036); R8 qwen 0.615, gemini-3.1 0.602 (results/R8-*). Tests 95/95.
- Problems: noise floor: on the 88 fast-path questions retrieval and prompt were identical to R3, yet 0.636 vs 0.610
  (6 better / 12 worse) = ~0.03 run-to-run noise. Router on the critical path: TTFT +560 ms (median, fast path).
- Waiting on owner: DuckDNS token; Vercel env retype. Cerebras trial ends 2026-12-24.
- Next step: when ~/eval-queue.status shows QUEUE END, scp results/R7b-fast-norouter__* to the laptop, check the gate
  (overall >= 0.577 and p50 <= ~1950 ms); pass -> PIPELINE=fast in VM infra/.env + backend restart; fail -> hybrid stays.

## 2026-12-20 - Days 10-12 deploy: new code live on the VM, eval queue started (R7, golden, R8)

- Done: VM moved from 55ac58d to 815d942 (pull, Redis added, backend + mcp rebuilt); staging containers removed; `fast`
  pipeline smoke-tested once (cache miss, route fast, stored); eval queue started 16:23 UTC. Live pipeline stays hybrid.
- Files: none in code. Golden set frozen earlier (commit 815d942: 22 of 25 reviewed kept, 3 replaced by spares). The
  laptop's docs/decisions.md had been overwritten by an old copy; restored from git before any commit.
- Numbers: none from saved runs (queue still running). Smoke test only: ~4.1 s total, 3.1 s of it the answer model.
- Problems: in the smoke test BM25 and vector search ran one after the other. Likely cause (from the code, unconfirmed):
  the pool opens with 1 connection, so the first question after a restart waits ~50 ms. Check a later R7 trace; possible
  fix min_size=2, only after the queue. The second smoke question (cache hit) was not run; cache-replay covers it.
- Waiting on owner: DuckDNS token, Vercel env retype. Cerebras balance $3.76 on 2026-12-20, trial ends 2026-12-24; the
  queue needs about $2.2-2.7 (estimate: judge ~$0.85 + Qwen answers ~$1.3-1.8).
- Next step: `tail -n 20 ~/eval-queue.status` on the VM. If R7-fast is DONE, compare it with R3 (0.607, p50 1772 ms).
  No git pull, rebuild or reboot on the VM until `QUEUE END`. CI (Day 13) can be built meanwhile on "go".

## 2026-12-02 - Days 10-12 code (calendar Day 11, evening): golden set drafted, trace panel, R7 + R8 code, Results page; no runs yet

- Done: built and tested Days 10-12 code: golden set generator (5 types x 20, code checks, absence search), trace panel
  (done.steps), R7 pipeline `fast` (Redis semantic cache 0.92 + number guard, router gpt-oss-20b in parallel with the
  search, BM25 on a 2nd connection, backup answerer cerebras/qwen-3.8-27b), R8 `answerer` option, list_price cost fix,
  eval queue (auto-resume), /results page. Golden draft generated on the VM (staging copy ~/gw-stage). Owner switched
  back to the step-by-step procedure (owner runs VM commands).
- Files: evals/{make_golden,cache_check,export_results}.py (new), evals/run_answers.py, backend/groundwork/{cache/semantic.py,
  llm/router.py (new), api/main.py, llm/gateway.py, observability/tracing.py}, backend/tests/test_fast.py (new),
  configs/models.yaml, infra/{docker-compose.yml, eval_queue.sh, queue.txt}, frontend/{app/results/page.tsx,
  components/TracePanel.tsx, lib/trace.ts, lib/results.json (new), RunStats, TurnView, TopBar, Workspace, ask, types}.
- Numbers: none from saved runs. Staging checks (not runs): cache hit 34.5 ms vs 3.3 s fresh; threshold check (dev 100,
  30 rewordings): max different-question similarity 0.776, rewordings hit 80% at 0.92, 0 false hits (VM ~/gw-stage/
  results/cache-check-threshold__20261202-153439, not in the repo). Golden: 160 generated, 149 passed checks.
  Tests: backend 93/93, frontend 26/26, next build OK.
- Problems: free-tier limits found: gemini-3-flash-preview 20 RPD, gemma-4-31b 16K input tokens/min, Groq qwen daily
  token limit (golden stopped at 97/160, finished on Cerebras); Cerebras judge also 150 req/hour (dev run ~4 h);
  Google 503 overload broke the live site 14:25 UTC (no backup model live yet). The autonomous batch cost many tokens.
- Waiting on owner: hand-check 25 questions in evals/golden_review.md (keep / drop: reason), then say "review done";
  commit the code; DuckDNS token; Vercel env retype; check Cerebras credit balance (cloud.cerebras.ai -> Billing).
- Next step: owner finishes the hand-check -> assistant runs make_golden.py apply-review on the laptop (freeze, fix
  generator note) -> owner commits golden files -> deploy on VM (pull, redis, rebuild) -> start infra/eval_queue.sh.

## 2026-12-02 - Day 9 (calendar Day 11): R6 guardrails built, probed twice, measured on dev 100; not served

- Done: guardrails module (exact-quote check in code, support judge on Groq gpt-oss-120b, retry once, prune or
  refuse), API pipeline `guarded` (SSE events checking/verify/retract, done.answer/evidence/guardrails), MCP tool
  verify_quote, harness `--pipeline guarded --per-type N` + R6 metrics, UI quote-check step and verified quotes,
  evals/check_injection.py. R6b fix after probe 1: short quotes accepted only as whole document lines, < > = % kept.
- Files: backend/groundwork/guardrails/{quotes,verify}.py (new), api/main.py, llm/answer.py, tools/server.py,
  configs/models.yaml, evals/run_answers.py, evals/check_injection.py, backend/tests/test_guardrails.py (new),
  frontend/{lib/evidence.ts (new), lib/types.ts, lib/ask.ts, lib/history.ts, components/TurnView.tsx, AnswerText.tsx,
  Workspace.tsx}, results/R6-guardrails__20261202-080143/, results/leaderboard.md.
- Numbers: R6 overall 0.557 / correct 0.660 / complete 0.614, p50/p95 3704/18404 ms, 2.78 LLM calls, quotes found 0.970,
  retried 0.39, refused answerable 5/96 (results/R6-guardrails__20261202-080143) vs R3 0.607. Per question vs R3:
  11 better / 17 worse. Probes (data/probe, 2 per type, seed 9; R3 0.595 there): R6 0.561, R6b 0.543, both < gate 0.565.
  Injection smoke test (3 synthetic cases): leaks R0 prompt 1/3, R6 prompt 0/3. Tests: backend 72/72, frontend 20/20.
- Problems: answers ~32% shorter (median 475 -> 325 chars; detail moves into the stripped EVIDENCE block); verifier too
  strict on counts/"most"; conflict rule invents conflicts; p95 18.4 s; answer cost n/a (no LiteLLM price for the
  Groq verifier calls). LaTeX/Tectonic download was blocked by the permission classifier.
- Waiting on owner: commit today's wrap files + R6 run folder; regenerate the DuckDNS token; retype the Vercel env value;
  pin the repo + About box (repo is public now).
- Next step: Day 10: golden set (~100 synthetic questions, hand-checked sample) + trace panel in the UI; explain the
  design first, wait for "go".

## 2026-12-02 - Day 8b (calendar Day 11): R5 run, diagnosis, R5b fixes + 20-question probe; agent not shipped

- Done: R5 agent answer run on dev 100 via the API. Per-question diagnosis: RRF over the agent's searches pushed R3's
  answer docs out (9 lost), the planner invented quoted company names (11 questions), judge noise. Built R5b (commit
  f3992c4): anchor search (search_all on the question as asked = R3 search, before planning), anchored fusion (anchor
  top 5 always kept, places 6-10 by RRF), query guard (unseen quoted names and OR/AND removed). 20-question probe failed
  the gate, so tuning stopped. PIPELINE stays hybrid. Leaderboard regenerated with R5.
- Files: backend/groundwork/agent/graph.py, backend/groundwork/api/main.py, backend/tests/test_agent.py,
  results/R5-agent__20261201-150851/ (committed b8633c5), results/leaderboard.md.
- Numbers: R5 overall 0.544 / correct 0.670 / complete 0.583, recall@10 0.637, p50/p95 11289/14235 ms, 2.66 LLM calls
  (results/R5-agent__20261201-150851) vs R3 0.607 (results/R3-hybrid-fixed__20261201-105300). Probe only (data/probe,
  first 20 dev = all basic): R3 0.829, R5 0.721, R5b 0.721, R5b p50 6.4 s. Estimate: best of R3/R5 per type = 0.639.
  Tests: backend 46/46.
- Problems: the agent's extra docs still displace R3's places 6-10. The probe was all `basic` (wrong slice choice). The
  VM `git pull` was blocked by VM copies of committed run folders, and the first probe ran old code (deleted, rerun).
  Smart App Control now blocks litellm's DLL in laptop tests (ran via a scratchpad stub runner).
- Waiting on owner: commit the wrap files; repo public + About + pin; regenerate the DuckDNS token; retype the Vercel
  env value.
- Next step: Day 9 R6 guardrails: explain the design (quote check, support judge, refuse, conflicts, retry once), wait
  for "go".

## 2026-12-01 - Day 8 (calendar Day 10): R5 agent + MCP tool server built and deployed; R3 answer baseline run

- Done: LangGraph agent (Route -> Plan -> Retrieve -> Read -> Draft -> Verify pass-through) with budget 3 searches /
  4 LLM calls / 2 plan rounds / 30 s; MCP server (8 tools: search_all + 6 per-source + get_document) as compose service
  `mcp` (internal, stateless HTTP); follow-up memory (Route rewrites with the last 3 turns; UI sends history);
  source filters in BM25 (literal field, index rebuilt) and vector (iterative scan); API `pipeline` + /api/config;
  harness `--api` mode. Deployed on the VM; smoke test OK (real Gemini tool calls, correct runbook cited).
- Files: backend/groundwork/{agent/graph.py, agent/toolclient.py, tools/server.py (new), api/main.py, llm/gateway.py,
  retrieval/{bm25_pg,vector,hybrid}.py, ingest/load_pg.py}, backend/tests/test_agent.py (new), evals/run_answers.py,
  infra/docker-compose.yml, configs/models.yaml, frontend/{lib/history.ts, lib/ask.ts, lib/types.ts, Workspace.tsx}.
- Numbers: R3 hybrid answers overall 0.607, correct 0.700, complete 0.650, p50/p95 1772/4608 ms via API on the VM
  (results/R3-hybrid-fixed__20261201-105300) vs R0 0.580 (results/R0-bm25__20261123-074058). Tests: backend 42/42.
- Problems: filtered vector search is slow when cold (probe: 2346 ms cold, 102 ms warm, docs+confluence); left to R7.
  R5 run not started: Gemini free quota (~500/day) was used by the R3 run. Rate limits restored after the run.
- Waiting on owner: commit today's files; repo public + About + pin; regenerate DuckDNS token; retype Vercel env value.
- Next step: R5 run on the VM (rate limits 0, `--pipeline agent --run-id R5-agent`), compare with R3 0.607, then
  decide (with owner) whether PIPELINE=agent goes live.

## 2026-11-30 (afternoon) - Day 7 (calendar Day 9): public deploy, rate limits, chat threads, public traces, README

- Done: public link live. UI https://groundwork-six-omega.vercel.app (Vercel), API https://groundwork-rag.duckdns.org
  (Caddy 2.11.9 + Let's Encrypt; Oracle ingress 80/443 + iptables, persisted). API: rate limits (10/IP/h, 300/day,
  429 + Retry-After), CORS allow-list, proxy headers from the Docker network, Docker healthcheck, public Langfuse traces.
  UI: conversation threads (history v2), mobile New chat, example questions chosen from R3 hits and checked live,
  guidance text, env-URL trim. README with live screenshots and a results chart built from metrics.json. Git history
  rewritten (filter-repo) to drop private files; the learning log is now local only.
- Files: backend/groundwork/api/{ratelimit.py (new), main.py}, backend/tests/{test_ratelimit.py (new), test_api.py},
  backend/Dockerfile, infra/{docker-compose.yml, caddy/Caddyfile (new), .env.example}, frontend/lib/{history.ts (new),
  history.test.ts (new), ask.ts, types.ts}, frontend/components/*, README.md, docs/images/*, .gitignore.
- Numbers: no new runs; README cites existing results/ folders. Tests: backend 23/23, frontend 15/15.
- Problems: Vercel env value had a trailing space (every call invalid; fixed by trim). Langfuse public view shows step
  timings and cost but not inputs/outputs to logged-out visitors. R3 misses some questions (e.g. qst_0193), so examples
  follow a rule. First filter-repo run hit the real repo (clone skipped); it refused, nothing changed.
- Waiting on owner: commit the README image fix + wrap files; make the repo public; About box + pin; regenerate the
  DuckDNS token; retype the Vercel env value without the space; delete gw-rewrite now, groundwork-backup.git in a week.
- Next step: Day 8 R5 (LangGraph agent + MCP tools + budget, follow-up memory in Route): explain the design, wait for "go".

## 2026-11-30 - Day 6 (calendar Day 9): Next.js evidence UI on /api/ask SSE + snippet per source, live via SSH tunnel

- Done: API `sources` event now carries `snippet` (best-matching fixed chunk per doc by stored vector, then the ~300-char
  window with most question words; new traced step select-snippets). Next.js 16 UI in frontend/: history, streamed answer
  with numbered citation chips linked to evidence cards (snippet, BM25/vector ranks, doc id), run stats strip (retrieval,
  TTFT, total, tokens, list cost, provider) + trace link, light/dark, mobile. Own SSE parser (fetch, POST). Pushed
  229ad96 (snippet), d0d6967 (frontend); VM deployed (GIT_COMMIT=d0d6967, 10/10 sources with snippets); owner saw it in Edge.
- Files: backend/groundwork/retrieval/snippet.py (new), api/main.py, backend/tests/test_snippet.py (new), test_api.py;
  frontend/{app,components,lib}, package.json, next.config.ts, .env.example.
- Numbers: none from results/ (not a ladder run). Smoke: tests 17/17 backend (VM), 10/10 frontend; SSE through the Next
  proxy sources 252 ms, first token 1.24 s; retrieve with snippets 118-157 ms; one Gemini TTFT 9.7 s (free tier variance).
- Problems: laptop port 8000 is used by another app -> tunnel on 8010. Next 16 blocks dev assets on 127.0.0.1 (use
  localhost), auto-writes AGENTS.md (agentRules: false). A dev server I started survived TaskStop (killed next session).
  Owner's tunnel dropped once (ECONNRESET) -> ServerAliveInterval=30. "View trace" opens only for the Langfuse owner.
- Waiting on owner: commit the wrap files; docs/imp_results.txt still untracked (commit or ignore).
- Next step: Day 7 deploy + README v1 (Caddy HTTPS, CORS for Vercel, Docker healthcheck, rate limits, Vercel frontend,
  public trace links, scrub CLAUDE.md from git history): explain the design first, wait for "go".

## 2026-11-29 (evening) - Day 5 rest (calendar Day 8): FastAPI SSE streaming API + Langfuse tracing, live on the VM

- Done: POST /api/ask streams sources -> token* -> done/error over R3 hybrid-fixed + the R0 prompt (Gemini); GET /api/health;
  one Langfuse trace per question (retrieval steps, generation with tokens, cached tokens, list cost, TTFT); backend Docker
  service on 127.0.0.1:8000. Fixed on the VM: first-request project lookup moved to startup, cached-token buckets, disconnect
  left traces unended (async endpoint now closes the generator). Pushed 2dbf226, 968c7aa, d5855f9.
- Files: backend/groundwork/api/main.py, observability/tracing.py (new); llm/gateway.py (Stream), llm/answer.py, retrieval/hybrid.py
  (fuse, fetch_docs); backend/Dockerfile, .dockerignore, requirements(-dev).txt, infra/docker-compose.yml, backend/tests/test_api.py (10 tests).
- Numbers: none from results/ (not a ladder run). Smoke only: warm retrieve 58.7-96.6 ms, TTFT 0.93-1.17 s.
- Problems: laptop Smart App Control now blocks litellm's native DLL (worked on Nov 23): no LiteLLM on the laptop, so answer
  evals and full tests run on the VM. Requests right after a restart get "connection reset" until startup completes.
- Waiting on owner: commit the wrap files; say if docs/imp_results.txt is committed or ignored.
- Next step: Day 6 frontend (Next.js chat UI consuming /api/ask SSE, sources + citations, trace link): explain design, wait for "go".

## 2026-11-29 - Day 5 (calendar Day 8): R4 reranker built and measured; live link stays on R3 hybrid

- Done: cross-encoder reranker over hybrid top N (title + best fixed chunk per doc, ONNX on the VM CPU); v2-m3 exported to
  ONNX (parity 4.65e-06); int8 dynamic quantization; speed bench; 9 dev-100 runs; MiniLM tried for the live link. Pushed (dd21ca7..0270c73).
- Files: backend/groundwork/retrieval/{rerank,export_reranker,quantize_reranker}.py (new), vector.py, hybrid.py (qvec reuse),
  backend/requirements-export.txt (new), evals/run_retrieval.py (rerank retriever, stage timings, KS up to 50), results/R4-* (9).
- Numbers (dev 100, recall@10 / p50): pool k50 recall@50 0.810, @10 0.670 (results/R4-pool-hybrid-fixed-k50-retrieval__20261129-051829);
  official R4 = v2-m3 int8 c50 0.717 / 44,156 ms (results/R4-rerank-bge-reranker-v2-m3-int8-c50-retrieval__20261129-082233);
  v2-m3 fp32 0.689 / 124,658 ms; base fp32 0.699 / 36,253 ms; base int8 c50 0.702 / 14,247 ms; base int8 c20 0.685 / 5,796 ms;
  MiniLM int8 c30 0.659 / 1,701 ms, int8 c50 0.648, fp32 c50 0.657 (all results/R4-rerank-*__20261129-*). R3 = 0.670.
- Problems: VM ARM CPU is compute-bound; no reranker that helps fits a 2 s budget. MiniLM (MS MARCO) fits but hurts recall.
  Contended timing (two jobs at once) wasted one run; scp twice run on the VM side.
- Decided: official R4 row = v2-m3 int8 c50; live link serves R3 hybrid without a reranker (owner "go").
- Waiting on owner: commit the wrap files.
- Next step: Day 5 rest: FastAPI SSE streaming endpoint over hybrid search + Langfuse tracing: explain the design first, wait for "go".

## 2026-11-28 - Day 4 cont. (calendar Days 6-7): R2 source-aware embedding, load, evals; chunking decided (fixed)

- Done: R2 embedding ran on Kaggle (editor, T4, queue 5): 2,452,799 chunks, 383.6 chunks/s, 6,483 s -> dataset
  groundwork-chunks-source (2.8 GB). Loaded chunks_source + HNSW m16/efc200 (1,861 s, 4,774 MB); R2 + hybrid-source evals;
  per-question analysis. Colab backup notebook built (first run's output lost; fixed). Results pushed (5a3ee72, bfae19e).
- Files: notebooks/colab_embed/groundwork_embed_source.ipynb (new), docs/decisions.md, results/leaderboard.md,
  docs/command-cheatsheet.md, results/R2-vector-source-retrieval__20261128-062653, results/R3-hybrid-source-retrieval__20261128-062706.
- Numbers (dev 100, Oracle VM): R2 vector-source recall@10 0.413, hit@10 0.479, p50 65.3 / p95 94.8 ms
  (results/R2-vector-source-retrieval__20261128-062653) = ties fixed on the same index 0.413
  (results/R1-vector-fixed-efc200-retrieval__20261125-070817); per question 7 better / 8 worse / 79 same.
  Hybrid-source 0.648, hit@10 0.723, p50 121.5 / p95 204.2 ms (results/R3-hybrid-source-retrieval__20261128-062706) vs hybrid-fixed 0.670.
- Problems: Kaggle queue stalled 2 days; Colab output lost on runtime recycle, then daily GPU limit. VM latency varies
  with cache (fixed efc200 p50 109.5 ms vs R2 65.3 ms): no speed claim between chunkings.
- Decided: fixed chunks for all later rungs; official R3 = hybrid-fixed 0.670 (BM25-only 0.679 still higher).
- Waiting on owner: commit today's wrap files; "go" for R4.
- Next step: Day 5 R4 reranker: explain design (model, candidates, which text per long doc, ARM CPU speed), wait for "go".

## 2026-11-25 (evening) - Day 4 cont. (calendar Day 5): R3 code + interim runs; R2 Kaggle run stuck in the GPU queue

- Done: pg_search 0.27.1 (real BM25) added to Postgres via a custom image (pgvector 0.8.7-pg18 + pg_search, checksum
  pinned); BM25 index on docs (title+content, English stemming) built on the VM in 77 s, 881 MB; RRF hybrid retriever;
  eval retrievers bm25-pg / hybrid-fixed / hybrid-source; per-question analysis of hybrid vs BM25. efc200 runs committed.
- Files: infra/db/Dockerfile (new), infra/docker-compose.yml, infra/db/init.sql, backend/groundwork/ingest/load_pg.py
  (bm25 step), retrieval/bm25_pg.py + retrieval/hybrid.py (new), evals/run_retrieval.py.
- Numbers (dev 100, Oracle VM): BM25 in Postgres recall@10 0.679, hit@10 0.734, p50 31.5 / p95 40.9 ms
  (results/R3-bm25-pg-retrieval__20261125-093614). Hybrid BM25 + fixed vectors, RRF k60, depth 50: recall@10 0.670,
  hit@10 0.734, p50 126.9 / p95 195.0 ms (results/R3-hybrid-fixed-retrieval__20261125-093617). Better on 4, worse on 10.
- Problems: Kaggle T4 editor session queue 551 -> 642 -> 1105 (no start in ~6 h); the R2 embed never started.
  VM cleanup needs `sudo rm` (results written by root). config.yaml records `db: keyword.sqlite` for non-keyword runs.
- Waiting on owner: start the R2 Kaggle editor run (notebook groundwork-embed-source is pushed, code dataset versioned,
  secret ticked, T4 x2, Internet on); owner chose editor-only (no Save Version batch run).
- Next step: Kaggle editor Run All on groundwork-embed-source; after `publish: saved`, on the VM download + load
  chunks_source (ef_construction 200), run `vector-source` (R2) and `hybrid-source`; official R3 = BM25 + better chunking.

## 2026-11-25 - Days 3-4 (chunker, Kaggle embed, Postgres+pgvector on Oracle, R1 vector-only done)

- Done: chunker (fixed 400/50 + source-aware); Kaggle embed job (interactive session + publish to a private dataset);
  Docker + Compose on the VM; Postgres 18/pgvector 0.8.7 compose; docs (511,962) and chunks_fixed (2,030,941) loaded;
  HNSW built; ONNX query encoder; R1 eval, exact-search check, ef_search sweep, HNSW rebuild with ef_construction 200.
- Files: backend/groundwork/ingest/{chunk.py,load_pg.py}, retrieval/vector.py, notebooks/kaggle_embed/{embed.py,prepare.py},
  infra/{docker-compose.yml,db/init.sql,.env.example}, backend/requirements.txt, evals/run_retrieval.py.
- Numbers (dev 100, Oracle VM): R1 recall@10 0.434, hit@10 0.511, p50 39.6 / p95 58.8 ms
  (results/R1-vector-fixed-retrieval__20261125-060128). Exact (no index) 0.477, p50 4223 ms
  (results/R1-vector-fixed-exact-retrieval__20261125-061149). ef_search 200/400/800: 0.423 each, p50 28.1/32.6/40.8 ms
  (results/R1-vector-fixed-ef{200,400,800}-retrieval__20261125-0632*). ef_construction 200: 0.413 (ef 100), 0.423 (ef 400)
  (results/R1-vector-fixed-efc200*__20261125-0708*, on the VM, NOT yet copied to the laptop). R0 BM25 is still 0.656.
- Problems: Kaggle batch queue stuck for hours (fixed: interactive session). NUL bytes in 37 docs (stripped). HNSW build
  failed on 2 GB /dev/shm (fixed: 10 GB). keyword.py shadows stdlib `keyword` (run with python -I). HNSW misses 5 dev
  questions that exact search ranks #1-#8, even at ef 800 or ef_construction 200: cause unknown (dense-cluster guess).
  First ef sweep ran on a cold cache after a reboot (deleted, rerun warm).
- Waiting on owner: scp + commit the two efc200 runs, then VM cleanup (commands in the learning file, section 11); "go" for R2.
- Next step: R2 = Kaggle source-aware embedding run (prepare.py --strategy source --limit 0, interactive T4 session),
  then load chunks_source with ef_construction 200 and run R2 retrieval eval on the VM.

## 2026-11-23 - Day 2 done (R0 answer run saved, judge on Cerebras, warm-up added)

- Done: judge provider set to Cerebras (gpt-oss-120b, free trial); gateway paces requests per model (5 RPM for the
  judge); judge cost added to run summaries; full R0 answer run; warm-up step added to both eval scripts; first push done.
- Files: configs/models.yaml, backend/groundwork/llm/gateway.py, evals/run_answers.py, evals/run_retrieval.py,
  .gitignore (CLAUDE.md ignored), docs/decisions.md, docs/command-cheatsheet.md, docs/our-all-chat-learning.md.
- Numbers (results/R0-bm25__20261123-074058, dev 100, own judge): overall 0.580, correctness 0.660, completeness 0.632,
  answer doc recall 0.633, latency p50 5151 ms / p95 10302 ms (laptop, dev-only), answer cost $0.00539 per question,
  judge 602 calls / 467,406 tokens / $0.2109. BM25 found no expected doc for 24 of 94 questions (avg score 0.042 vs 0.757).
- Problems: R0 p95 includes cold-disk reads (R0 not re-run, labelled). Warm-up only partly steadies laptop timing
  (6 GB RAM vs 4.25 GB index), so final latency comes from the Oracle VM. Judge estimate was 368K tokens, actual 467K.
  CLAUDE.md and the learning file were pushed by `git add .` (repo is private).
- Waiting on owner: untrack CLAUDE.md (`git rm --cached`); keep the learning file private or public; today's changes
  are not committed yet. Ownership check: done.
- Next step: Day 3 (source-aware chunking, Kaggle embedding job, Docker on Oracle), only on the owner's "go".

## 2026-11-22 - Day 1 done, Day 2 in progress (Oracle VM, keyword index, R0 retrieval, gateway + judge)

- Done: Oracle VM created and SSH works; Groq key set; full FTS5 keyword index built (511,962 docs, 628 s);
  R0 retrieval eval; LiteLLM gateway, answer generator, own judge (Onyx prompts verbatim), answer-eval runner.
- Files: backend/groundwork/ingest/build_fts.py, retrieval/keyword.py, llm/gateway.py, llm/answer.py,
  evals/run_retrieval.py, evals/judge.py, evals/run_answers.py, configs/models.yaml, docs/command-cheatsheet.md.
- Numbers (results/R0-bm25-retrieval__20261122-015512, dev 100): recall@5 0.585, recall@10 0.656,
  recall@20 0.727, hit@10 0.745, search p50 1813 ms / p95 3901 ms (laptop CPU). No answer score saved yet.
- Problems: 4 doc_ids are reused for 2 docs each (UNIQUE dropped, search dedupes). BM25 OR-queries were 45 s
  (fixed with rank-first subquery, 1.3-2.2 s). gemini-2.5-flash closed to new users -> gemini-3.5-flash-lite.
  A 5-question probe (scratch, not saved) measured ~611 judge tokens/call -> ~368K tokens per dev run, over
  Groq's ~200K TPD (docs figure, unverified for this account).
- Waiting on owner: judge provider choice (1 = Cerebras free trial, same gpt-oss-120b; 2 = Groq only, ~2 days
  per run); Groq TPD from console.groq.com/settings/limits; Cerebras key in .env (stop if it asks for a card);
  first git push; ownership check;whether to delete the "commit-and-push-directly" memory (conflicts rule 9).
- Next step: set the judge in configs/models.yaml per the owner's choice, test it live, then run
  `python evals/run_answers.py --run-id R0-bm25` (dev 100) and teach answer.py, judge.py, run_answers.py.

## 2026-11-21 - Session system

- Done: moved the daily log out of CLAUDE.md into this file; added docs/decisions.md and the /start and /wrap
  commands, so each new session loads little context.
- Files: CLAUDE.md (routine + context sections), docs/progress-log.md, docs/decisions.md,
  .claude/commands/start.md, .claude/commands/wrap.md, .claude/context/ (private chat history, git-ignored).
- Numbers: none.
- Next step: unchanged, see 2026-11-20.

## 2026-11-20 - Day 0: setup and planning

- Done: repo skeleton, 3 scripts, fixed dev slice (evals/dev_slice_100.json), Langfuse skill, noreply git identity,
  remote set. Dataset downloaded and facts verified (see CLAUDE.md).
- Unrun, uncommitted: backend/groundwork/ingest/build_fts.py, backend/groundwork/retrieval/keyword.py (R0 inputs).
- Numbers: none yet.
- Waiting on owner: first git push, Oracle ticket, Groq key, ownership check (before going public).
- Next step: when the owner says setup is done and gives "go", start Day 1 (repo + keyword index + eval harness).
