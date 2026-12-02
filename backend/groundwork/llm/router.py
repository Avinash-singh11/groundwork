"""Router (R7): a small, fast model decides which path answers a question.

  fast   one hybrid search (R3) + one answer call: ~2 s. Right for a question about one specific event, decision,
         setting or document, which one or two documents answer.
  agent  the R5b agent (plans several searches through the MCP tools): ~11 s. Worth it only when the answer has to be
         assembled from many documents.

Why: R5 (agent for every question) scored below R3 overall, but above it on the broad question kinds (dev 100,
own judge: project_related 0.577 vs 0.430, completeness 0.327 vs 0.250, miscellaneous 0.938 vs 0.562; results/
R5-agent__20261201-150851 vs results/R3-hybrid-fixed__20261201-105300). The prompt describes those kinds in general
terms; it is not written from the dev questions themselves.
A router failure (error, unreadable reply) sends the question down the fast path: the cheap default.
"""
import json
import re
from dataclasses import dataclass

from groundwork.llm.gateway import LLMResult, complete, resolve

ROUTER = "router"  # role in configs/models.yaml
PATHS = ("fast", "agent")

ROUTER_PROMPT = """You route questions for a search assistant over a company's internal data (chat, email, tickets, \
documents, CRM, meeting notes). Choose how the question should be answered:

"fast": the question is about ONE specific thing: an incident, decision, setting, number, fix, meeting, customer \
deal or document. One or two documents about that thing will answer it. Most questions are like this, even long \
detailed ones.

"agent": the answer must be ASSEMBLED FROM MANY documents, for example:
- an overview, status or history of a whole project, initiative, customer account or team
- every / all / each item of some kind, a list or a count across many cases or a time period
- comparing several separate things, or what changed across several events over time
- a broad or open question that no single document answers

Question: {question}

Reply with only a JSON object: {{"path": "fast" or "agent", "reason": "max 12 words"}}"""


@dataclass
class Route:
    path: str  # "fast" | "agent"
    reason: str
    llm: LLMResult | None  # None when the call failed
    error: str | None = None


def route(question: str, call=complete) -> Route:
    """call = gateway.complete (tests pass a fake). reasoning_effort low: gpt-oss thinks briefly, so the
    route costs ~0.3-0.6 s instead of seconds."""
    try:
        res = call(ROUTER, [{"role": "user", "content": ROUTER_PROMPT.format(question=question)}],
                   max_retries=1, reasoning_effort="low")
    except Exception as e:
        return Route("fast", "router failed: fast path by default", None, f"{type(e).__name__}: {str(e)[:200]}")
    m = re.search(r"\{.*\}", res.text, re.DOTALL)
    try:
        data = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        data = {}
    path = str(data.get("path", "")).strip().lower()
    if path not in PATHS:
        return Route("fast", "unreadable router reply: fast path by default", res, f"reply: {res.text[:200]}")
    return Route(path, str(data.get("reason", ""))[:200], res)


def model() -> str:
    return resolve(ROUTER)
