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

_CONFIG = yaml.safe_load((ROOT / "configs/models.yaml").read_text())
MODELS: dict[str, str] = _CONFIG["models"]
RPM_LIMITS: dict[str, float] = _CONFIG.get("rpm_limits", {}) or {}
_last_call: dict[str, float] = {}  # model id -> time.monotonic() of the last request sent


def _pace(model_id: str) -> None:
    """Wait so requests to this model stay under its configured requests-per-minute limit."""
    rpm = RPM_LIMITS.get(model_id)
    if not rpm:
        return
    gap = 60.0 / rpm + 0.5  # small margin, so clock jitter never pushes us over the limit
    wait = _last_call.get(model_id, 0.0) + gap - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_call[model_id] = time.monotonic()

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
        _pace(model_id)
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
