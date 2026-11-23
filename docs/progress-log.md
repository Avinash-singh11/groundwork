# Progress log

Newest entry at the top. One entry per session, written by `/wrap`. 15 lines or fewer per entry.
Numbers only from saved runs in `results/` (write the run folder next to each number).

---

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
