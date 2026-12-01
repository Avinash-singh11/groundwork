"""R6 guardrails: every claim in an answer must rest on an exact quote that really exists in a retrieved document.

  quotes.py   code only (no LLM): split an answer into its body and its EVIDENCE block, check each quote word for word
              against the document it names, split the body into sentences, drop failed sentences, spot refusals.
  verify.py   the support judge (one LLM call, role "verifier"): is each sentence backed by the verified quotes?
              Plus check() = both checks together, and the feedback text for the one retry.

The API's "guarded" pipeline (groundwork/api/main.py) runs: draft -> check -> (fail: retry once with feedback ->
check) -> still failing: keep only supported sentences, or refuse when none are left.
"""
