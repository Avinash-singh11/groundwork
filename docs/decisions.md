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
