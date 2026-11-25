# Decisions

One row per decision: date, decision, why. Newest at the bottom. Never delete a row.
If a decision changes, add a new row that says what it replaces. Settled rows are not re-argued.

| Date | Decision | Why |
| --- | --- | --- |
| 2026-11-19 | Project: Groundwork, an evidence-first knowledge agent on EnterpriseRAG-Bench (MIT, 511,962 docs) | Public verified leaderboard; proves all 7 target skills |
| 2026-11-19 | A legal-domain version was dropped in favour of a public, MIT-licensed enterprise benchmark | Public data with a verified leaderboard |
| 2026-11-19 | Backup domain: finance (FinanceBench), same architecture | Fallback only; not used |
| 2026-11-19 | Real numbers only; every figure comes from a saved run in results/ | Credibility |
| 2026-11-20 | Free stack by default (Groq, Gemini free tier, local/Kaggle models); paid APIs only with owner approval | No budget needed |
| 2026-11-20 | Daily scores use a free judge labelled "own judge"; official score only from Onyx; cost shown at list price | Honest metrics |
| 2026-11-20 | Plan locked: 14 days, R0 BM25, R1 vector, R2 source-aware chunking, R3 hybrid RRF, R4 reranker, R5 agent + MCP, R6 guardrails, R7 speed/cost, R8 model comparison + full 500 + Onyx submission (replaces the earlier 6-week, 8-rung draft) | Owner approved |
| 2026-11-20 | Two Kaggle embedding runs (fixed-size chunks for R1, source-aware for R2) | Follow the ladder as written |
| 2026-11-20 | Never weaken the project. The live link serves the full 512K index on an Oracle Always Free VM. A Hugging Face Space or subset-only demo is rejected as the main deliverable (replaces the earlier subset-demo idea) | Owner rule: no fallbacks |
| 2026-11-20 | Describe the model stack as "Gemini and OpenAI-compatible APIs"; name OpenAI only if a real OpenAI run happened | Honesty |
| 2026-11-21 | Project memory lives in files: CLAUDE.md (rules + status), this file, docs/progress-log.md. One fresh session per task with /start and /wrap | Long sessions re-cached ~409K tokens after idle time |
| 2026-11-21 | Private context (planning chats, early plan) lives in .claude/context/ (git-ignored), never in the public repo | Personal working notes, not project documentation |
| 2026-11-21 | Solo project works directly on `main` (no feature branches). The owner runs all git commands; /wrap only prints them (replaces /wrap auto-commit and push) | Solo repo, no reviewers; owner wants to learn and run git themselves |
| 2026-11-21 | Rule 9: the assistant never runs state-changing git commands; it gives one-line commands with a short explanation so the owner learns git | Owner wants to learn git by doing it manually |
| 2026-11-21 | Rule 10: teach as we build (explain what, why, alternatives, how to run, how to read results; define new terms) | Owner wants to understand and explain every part |
| 2026-11-21 | Rule 11: owner runs commands for every new tool (Docker, Linux/SSH, CI, etc.) to learn; each command explained with flags, expected output, common error, exercise; /wrap updates docs/command-cheatsheet.md | Owner wants hands-on practice with every tool |
| 2026-11-21 | Git habit: never `git add .`; status, diff, add files by name, diff --staged, commit, push; one focused change per commit | Enterprise practice; keeps secrets and unrelated changes out of commits |
| 2026-11-22 | Oracle VM: VM.Standard.A1.Flex (ARM), 4 OCPU / 24 GB (`free -h` shows 23 Gi), 150 GB boot volume, Ubuntu 24.04, public subnet, ed25519 SSH key | Largest Always Free shape; enough RAM for Postgres+pgvector over 512K docs plus backend |
| 2026-11-22 | Reused doc_ids (4 ids, 2 docs each) are kept: no UNIQUE on doc_id, search dedupes by id, fetch_docs returns both docs | Dataset fact; one reused id is an expected answer doc, so dropping either doc would lose data |
| 2026-11-22 | All LLM calls go through a LiteLLM gateway; code asks for roles (answerer, judge), configs/models.yaml maps roles to models | Switching provider = one line; same retries and token/cost logging everywhere |
| 2026-11-22 | Answerer for R0-R7: gemini/gemini-3.5-flash-lite | gemini-2.5-flash is closed to new users; 3.5 Flash shows no free quota; Flash-Lite has ~500 RPD free |
| 2026-11-22 | Own judge = Onyx's published prompts verbatim (wholistic correctness + per-fact completeness), judge model gpt-oss-120b; provider still open (Cerebras trial vs Groq) | Same method as the leaderboard; measured ~368K judge tokens per dev run exceeds Groq's ~200K TPD |
| 2026-11-23 | Judge provider = Cerebras (`cerebras/gpt-oss-120b`, free trial: $5 credit to 2026-12-24, 5 RPM, 1M uncached tokens/day) for ALL ladder runs R0-R8; gateway paces requests per model from `rpm_limits` in configs/models.yaml (owner approved option 1) | Same judge model and exact Onyx method as the first plan; a dev run fits in one day (~2 h) instead of ~2 days on Groq; one provider for every run keeps scores comparable. Docs: no card charge unless credits are bought, auto-recharge off by default |
| 2026-11-23 | CLAUDE.md is private: listed in `.gitignore`, to be untracked with `git rm --cached`; history cleanup (or a fresh public repo) before going public on Day 7 | It holds private working rules, not project documentation |
| 2026-11-23 | Final latency numbers are measured on one fixed production-like machine, the Oracle VM, with earlier rungs re-timed there; laptop latency is labelled dev-only. Accuracy is machine-independent | The laptop (6 GB RAM) cannot hold the 4.25 GB index in cache, so its timings are noisy |
| 2026-11-23 | Eval harness runs 5 untimed warm-up searches on held-out questions (not in the dev slice) before timing; recorded as `warmup_queries` in config. R0 was not re-run and keeps its cold-cache caveat | A live server is always warm; avoids the cold first-query spike without pre-loading timed questions |
| 2026-11-23 | Project ownership check done (personal project on public data); removed from the waiting list | Owner's call |
| 2026-11-24 | Embedding model BAAI/bge-small-en-v1.5 (384 dims, CLS pooling, query prefix); chunks 400 tokens with 50 overlap (fixed) and source-aware sections up to 400 tokens | Small enough to embed 2M chunks on a free Kaggle T4 in about 2 h; 384-dim vectors keep the index near 4 GB on the VM |
| 2026-11-24 | Kaggle embedding runs in an interactive editor session (Save Version / run in the editor) and uploads its output to a private Kaggle dataset; the batch `kernels push` queue is not used | Batch runs stayed QUEUED for hours on this account; the interactive session started in minutes |
| 2026-11-25 | Database: Postgres 18 + pgvector 0.8.7 in Docker Compose on the Oracle VM; port bound to 127.0.0.1 only; data in a named volume; shm_size 10 GB | Pinned versions; never exposed to the internet; container can be recreated without data loss; parallel HNSW build needs maintenance_work_mem (8 GB) in /dev/shm |
| 2026-11-25 | VM gets code only by `git pull` with a read-only GitHub deploy key; results travel VM -> laptop by scp and are committed on the laptop | The VM never commits; one place (the laptop) owns git history |
| 2026-11-25 | NUL (0x00) bytes stripped from docs and chunks before loading (37 docs) | Postgres text cannot hold NUL; stripping both keeps chunk text an exact substring of its document |
| 2026-11-25 | Query encoder on the VM = BAAI's official ONNX file with onnxruntime (no PyTorch); verified cosine 0.9998+ against Kaggle's vectors | Same weights, ~15 MB runtime instead of several hundred MB |
| 2026-11-25 | Vector index standard for all runs from now: HNSW m 16, ef_construction 200, ef_search 100 (chunks_fixed already rebuilt this way) | ef_search 200-800 and ef_construction 200 gave no recall gain (0.41-0.43 vs exact 0.477); one setting for R2/R3 keeps one change per run |
| 2026-11-25 | Runs timed on a cold cache (just after a VM reboot) are deleted before commit and rerun warm; the deletion is logged | Cold-cache latency fell as work increased, which is invalid; recall was identical |
| 2026-11-25 | Keyword half of hybrid search = ParadeDB pg_search 0.27.1 (real BM25) inside the same Postgres, via a custom image `infra/db/Dockerfile` = pgvector/pgvector:0.8.7-pg18 + pinned, checksum-verified pg_search package; not Postgres built-in ts_rank (owner approved option B) | ts_rank has no IDF (rare-word weighting), the strength of keyword search on names and IDs, and must score every match of an OR query; pg_search keeps R3 a one-change run (BM25 like R0). Control run: 0.679 recall@10 vs R0 0.656 |
| 2026-11-25 | Fusion = plain RRF, k 60 (original paper value), 50 candidates per list; weights and depth are NOT tuned on the dev 100 | Tuning on the slice we score on would overfit; reordering the candidate union is R4's job (reranker) |
| 2026-11-25 | Official R3 = BM25 + whichever chunking wins R1 vs R2; the hybrid-fixed run is kept as an interim result | Ladder runs R2 before R3; one change per run |
| 2026-11-25 | Kaggle embedding runs only in the interactive editor session (owner choice), never Save Version / batch | Batch runs stayed QUEUED for hours on Day 3; owner wants to watch the run |
