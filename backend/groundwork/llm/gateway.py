"""LLM gateway: every model call in Groundwork goes through complete().

One place for: which real model a role maps to (configs/models.yaml), retries on
rate limits and transient errors, and measuring each call (latency, tokens, list-price cost).
LiteLLM turns every provider (Gemini, Groq, OpenRouter, OpenAI) into one OpenAI-style call.
"""
import json
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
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
_last_call: dict[str, float] = {}  # model id -> time.monotonic() of the last request slot handed out
_pace_lock = threading.Lock()  # the API serves requests on several threads; slots must not be handed out twice


def _pace(model_id: str) -> None:
    """Wait so requests to this model stay under its configured requests-per-minute limit.
    Each caller reserves the next free slot under the lock, then sleeps outside it until that slot."""
    rpm = RPM_LIMITS.get(model_id)
    if not rpm:
        return
    gap = 60.0 / rpm + 0.5  # small margin, so clock jitter never pushes us over the limit
    with _pace_lock:
        slot = max(time.monotonic(), _last_call.get(model_id, -gap) + gap)
        _last_call[model_id] = slot
    wait = slot - time.monotonic()
    if wait > 0:
        time.sleep(wait)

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
    # Part of input_tokens the provider read from its own prompt cache (billed cheaper; Gemini does this by itself
    # when a prompt starts the same as a recent one). Not our semantic cache (R7).
    cached_input_tokens: int = 0
    # Day 8 (R5): tools the model asked to call, when the request offered tools (the agent's planner):
    # [{"id": ..., "name": ..., "arguments": {...}}]. Empty for a plain text answer.
    tool_calls: list[dict] = field(default_factory=list)
    # The model's reply exactly as LiteLLM returned it, set when it asked for tools. A second planning round sends it
    # back unchanged: Gemini 3 attaches "thought signatures" to tool calls and rejects a conversation without them,
    # so a message rebuilt from name + arguments alone would fail.
    assistant_message: dict | None = None


def parse_tool_calls(message) -> list[dict]:
    """The OpenAI-style tool calls LiteLLM returns, as plain dicts. Arguments arrive as a JSON string; a call whose
    arguments are not valid JSON is dropped (the agent then simply makes one search fewer)."""
    calls = []
    for c in getattr(message, "tool_calls", None) or []:
        try:
            args = json.loads(c.function.arguments or "{}")
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(args, dict):
            calls.append({"id": c.id, "name": c.function.name, "arguments": args})
    return calls


def cached_tokens(usage) -> int:
    details = getattr(usage, "prompt_tokens_details", None)
    return int(getattr(details, "cached_tokens", 0) or 0)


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
        calls = parse_tool_calls(resp.choices[0].message)
        return LLMResult(
            text=(resp.choices[0].message.content or "").strip(),
            model=model_id,
            latency_s=round(latency, 3),
            input_tokens=resp.usage.prompt_tokens,
            output_tokens=resp.usage.completion_tokens,
            cost_usd=cost,
            retries=attempt,
            cached_input_tokens=cached_tokens(resp.usage),
            tool_calls=calls,
            assistant_message=resp.choices[0].message.model_dump(exclude_none=True) if calls else None,
        )
    raise RuntimeError("unreachable")


class Stream:
    """A streamed model call: iterate over it to get the answer text piece by piece, as the model writes it.

    After the loop ends: .result holds the same measurements as complete() (latency = whole call),
    .ttft_s = seconds from sending the request to the first text piece (time to first token, TTFT),
    .first_token_at = wall-clock time of that piece (Langfuse uses it to show TTFT on the generation).
    Retries happen only before the first piece arrives: after that, a retry would repeat text the user already saw.
    """

    def __init__(self, model: str, messages: list[dict], *, max_retries: int = 2, **kwargs) -> None:
        self.model_id = resolve(model)
        self.messages = messages
        self.max_retries = max_retries
        self.kwargs = kwargs
        self.result: LLMResult | None = None
        self.ttft_s: float | None = None
        self.first_token_at: datetime | None = None

    def __iter__(self) -> Iterator[str]:
        for attempt in range(self.max_retries + 1):
            _pace(self.model_id)
            t0 = time.perf_counter()
            chunks = []
            try:
                # include_usage: the provider sends token counts in the last chunk, so cost can be computed.
                resp = litellm.completion(model=self.model_id, messages=self.messages, timeout=180, stream=True,
                                          stream_options={"include_usage": True}, **self.kwargs)
                for chunk in resp:
                    chunks.append(chunk)
                    piece = chunk.choices[0].delta.content if chunk.choices else None
                    if piece:
                        if self.ttft_s is None:
                            self.ttft_s = round(time.perf_counter() - t0, 3)
                            self.first_token_at = datetime.now(timezone.utc)
                        yield piece
            except RETRYABLE:
                if attempt == self.max_retries or self.ttft_s is not None:
                    raise
                time.sleep(min(60, 2 ** (attempt + 1)))
                continue
            latency = time.perf_counter() - t0
            full = litellm.stream_chunk_builder(chunks, messages=self.messages)  # one response, as if not streamed
            try:
                cost = litellm.completion_cost(full)
            except Exception:  # model missing from LiteLLM's price table
                cost = None
            self.result = LLMResult(
                text=(full.choices[0].message.content or "").strip(),
                model=self.model_id,
                latency_s=round(latency, 3),
                input_tokens=full.usage.prompt_tokens,
                output_tokens=full.usage.completion_tokens,
                cost_usd=cost,
                retries=attempt,
                cached_input_tokens=cached_tokens(full.usage),
            )
            return
