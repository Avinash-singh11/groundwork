"""LLM gateway: every model call in Groundwork goes through complete().

One place for: which real model a role maps to (configs/models.yaml), retries on
rate limits and transient errors, and measuring each call (latency, tokens, list-price cost).
LiteLLM turns every provider (Gemini, Groq, OpenRouter, OpenAI) into one OpenAI-style call.
"""
import time
from dataclasses import dataclass
from pathlib import Path

import litellm
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
litellm.suppress_debug_info = True

MODELS: dict[str, str] = yaml.safe_load((ROOT / "configs/models.yaml").read_text())["models"]

# Errors worth retrying: rate limits and temporary provider/network trouble.
RETRYABLE = (
    litellm.RateLimitError,
    litellm.ServiceUnavailableError,
    litellm.InternalServerError,
    litellm.APIConnectionError,
    litellm.Timeout,
)


@dataclass
class LLMResult:
    text: str
    model: str
    latency_s: float
    input_tokens: int
    output_tokens: int
    cost_usd: float | None  # list price from LiteLLM's price table; None if the model is not in it
    retries: int


def resolve(model: str) -> str:
    """A role name ("judge") or a full model id ("groq/openai/gpt-oss-120b")."""
    return MODELS.get(model, model)


def complete(model: str, messages: list[dict], *, max_retries: int = 6, **kwargs) -> LLMResult:
    """Call a model and return its text plus measurements. Retries with backoff: 2, 4, 8 ... 60 s."""
    model_id = resolve(model)
    for attempt in range(max_retries + 1):
        t0 = time.perf_counter()
        try:
            resp = litellm.completion(model=model_id, messages=messages, timeout=180, **kwargs)
        except RETRYABLE:
            if attempt == max_retries:
                raise
            time.sleep(min(60, 2 ** (attempt + 1)))
            continue
        latency = time.perf_counter() - t0
        try:
            cost = litellm.completion_cost(resp)
        except Exception:  # model missing from LiteLLM's price table
            cost = None
        return LLMResult(
            text=(resp.choices[0].message.content or "").strip(),
            model=model_id,
            latency_s=round(latency, 3),
            input_tokens=resp.usage.prompt_tokens,
            output_tokens=resp.usage.completion_tokens,
            cost_usd=cost,
            retries=attempt,
        )
    raise RuntimeError("unreachable")
