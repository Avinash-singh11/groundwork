"""Own judge: EnterpriseRAG-Bench's published scoring prompts, run on our own judge model.

The two prompts are copied verbatim from the benchmark's repository (MIT licence):
github.com/onyx-dot-app/EnterpriseRAG-Bench, src/prompts/answer_evaluation.py (main branch, read 2026-11-22).
Scoring rules follow src/scripts/answer_evaluation/metrics_based_eval.py and src/utils/eval_utils.py:
- correctness: one call; "aligned" containing the word yes -> correct; failed parsing after 3 tries -> incorrect
- completeness: one call per answer fact; a fact counts if the first line of the reply contains "yes";
  score = validated facts / all facts * 100 (100 if a question has no facts)
Differences from the official evaluation (stated in every summary): a different judge model, no LLM
re-check of the gold document set, and citations removed by regex instead of by an LLM.
"""
import json
import re

from groundwork.llm.gateway import complete

ANSWER_WHOLISTIC_EVALUATION_PROMPT = """You are a wholistic and detail-oriented answer evaluator. Given a query, a gold answer, and a candidate answer, evaluate if the candidate answer aligned with the gold answer.
Use the following metrics for evaluating the answer:
- The candidate answer must provide loosely the same information as the gold answer. The core aspects directly asked by the query must be addressed in the candidate answer and they must not conflict with the gold answer.
- If there are any specific quantities mentioned in both answers, they must match.
- The candidate answer is not required to contain all of the same details as the gold answer.
- The candidate answer must address the key parts of the query, if it is missing anything critical to the question, it is misaligned.
- The candidate answer may contain more details, richer information, or other helpful relevant information than the gold answer, this is ok.
- The candidate answer may offer up additional loosely related information that adds to the context of the answer, this is ok as long as it does not lead the user to an incorrect conclusion (compared to the gold answer).
- Do not penalize the candidate answer for stylistic differences. If the candidate answer offers follow up questions, asks additional clarifications to the user, or offers additional context, \
this is ok as long as it contains the necessary information to answer the question.

There is a separate check for answer completeness, this is not in scope for this evaluation. However, if there are core parts of the question being left out, this is misaligned.

## Query
```
{query}
```

## Gold Answer
```
{gold_answer}
```

## Candidate Answer
```
{candidate_answer}
```

## Output Format
Output a JSON with "reason" and "aligned" fields. The "reason" field should be a as concise as possible (max 1 sentence) explanation of why the candidate answer is aligned or misaligned with the gold answer. \
The "aligned" field should be a simple "yes" or "no", use only those two strings literally and nothing else.

CRITICAL: Output only a JSON object with the following fields in the order shown below (with no additional text or formatting):
{{
  "reason": "reason for the classification",
  "aligned": "yes or no"
}}
"""

INDIVIDUAL_FACT_VALIDATOR_PROMPT = """You are an answer validator. Given an answer and a statement, determine if the answer is consistent with and contains the information in the statement. \
The answer may contain more details or richer information than the statement but as long as it does not contradict the statement, this is valid. \
If there are negative statements such as "The answer must not say...", it is valid if the answer mentions the statement with caveats or qualifications. \
It is valid if additional context is shared for completeness however hallucinations are not allowed. \
Output a simple yes or no for if the answer is consistent with and contains the information in the statement.

## Answer
```
{answer}
```

## Statement
```
{statement}
```

CRITICAL: output only a simple yes if the answer is consistent with the statement or a no if the answer does not contain the information in the statement or contradicts the statement.
"""


def _usage(res) -> dict:
    return {"calls": 1, "input_tokens": res.input_tokens, "output_tokens": res.output_tokens,
            "cost_usd": res.cost_usd or 0.0, "latency_s": res.latency_s}


def _add(total: dict, part: dict) -> None:
    for k, v in part.items():
        total[k] = total.get(k, 0) + v


def judge_correctness(query: str, gold_answer: str, candidate: str, model: str = "judge") -> dict:
    usage: dict = {}
    prompt = ANSWER_WHOLISTIC_EVALUATION_PROMPT.format(query=query, gold_answer=gold_answer, candidate_answer=candidate)
    for _ in range(3):
        res = complete(model, [{"role": "user", "content": prompt}])
        _add(usage, _usage(res))
        m = re.search(r"\{.*\}", res.text, re.DOTALL)
        try:
            data = json.loads(m.group(0)) if m else None
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict) and "aligned" in data:
            correct = re.search(r"\byes\b", str(data["aligned"]), re.IGNORECASE) is not None
            return {"correct": correct, "reason": str(data.get("reason", "")), "usage": usage}
    return {"correct": False, "reason": "judge output could not be parsed after 3 tries", "usage": usage}


def judge_completeness(answer: str, facts: list[str], model: str = "judge") -> dict:
    usage: dict = {}
    if not facts:
        return {"completeness": 100.0, "facts_ok": [], "usage": usage}
    ok = []
    for fact in facts:
        res = complete(model, [{"role": "user", "content": INDIVIDUAL_FACT_VALIDATOR_PROMPT.format(answer=answer, statement=fact)}])
        _add(usage, _usage(res))
        first_line = (res.text.splitlines() or [""])[0]
        ok.append("yes" in first_line.lower())
    return {"completeness": 100.0 * sum(ok) / len(facts), "facts_ok": ok, "usage": usage}
