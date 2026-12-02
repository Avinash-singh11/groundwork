"""Langfuse tracing: one trace per question, one child observation per pipeline step.

We create observations by hand (start_observation on a parent, then .end()), not with the
`with langfuse.start_as_current_observation(...)` form. The API streams from a generator that FastAPI resumes on
different worker threads, and the "current observation" form stores the parent in thread-local context, which
breaks when a generator moves between threads. Explicit parents work on any thread.

Keys come from the environment (LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL); the gateway import
loads .env first. Langfuse sends data in the background, so tracing adds no wait to the request.
"""
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from groundwork.llm import gateway  # noqa: F401  (loads .env before the Langfuse client reads the environment)
from langfuse import Langfuse

REQUIRED = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_BASE_URL")


def make_client() -> Langfuse:
    """The real client. Missing keys stop the server at startup, so it never runs untraced by accident."""
    missing = [k for k in REQUIRED if not os.environ.get(k)]
    if missing:
        raise SystemExit(f"Langfuse keys missing from the environment: {', '.join(missing)}")
    os.environ.setdefault("OTEL_SERVICE_NAME", "groundwork-api")  # otherwise traces say "unknown_service:python"
    # release = the git commit the image was built from, so every trace says which code answered.
    return Langfuse(release=os.environ.get("GIT_COMMIT", "unknown"))


@contextmanager
def step(parent: Any, name: str, as_type: str = "span", **fields) -> Iterator[Any]:
    """A child observation of `parent` for one pipeline step; ended even if the step fails.
    A failure is recorded on the observation (level ERROR + message) and then raised again."""
    obs = parent.start_observation(name=name, as_type=as_type, **fields)
    try:
        yield obs
    except Exception as e:
        obs.update(level="ERROR", status_message=f"{type(e).__name__}: {e}"[:500])
        raise
    finally:
        obs.end()


class Timeline:
    """Day 10 trace panel: every step of one request, with when it started and how long it took (ms since the
    request began), so the UI can draw the steps as a waterfall without asking Langfuse (no keys in the browser,
    ready the moment the answer is). wrap(root) returns the root observation with a recorder around it: every
    child, grandchild... started through it is recorded, on any thread.

    One step: {name, type, depth (1 = child of the root), start_ms, ms (None while running), model?, tokens?,
    cost_usd?, level? (WARNING | ERROR), status?}."""

    def __init__(self, t0: float) -> None:
        self.t0 = t0
        self.steps: list[dict] = []

    def now_ms(self) -> float:
        return round((time.perf_counter() - self.t0) * 1000, 1)

    def wrap(self, obs: Any) -> "RecordedObservation":
        return RecordedObservation(obs, self, None, 0)

    def export(self) -> list[dict]:
        return [dict(s) for s in self.steps]


class RecordedObservation:
    """A Langfuse observation that also writes its children into a Timeline. Anything else passes straight through."""

    def __init__(self, obs: Any, timeline: Timeline, rec: dict | None, depth: int) -> None:
        self._obs, self._tl, self._rec, self._depth = obs, timeline, rec, depth

    def start_observation(self, *, name: str, as_type: str = "span", **fields) -> "RecordedObservation":
        child = self._obs.start_observation(name=name, as_type=as_type, **fields)
        rec = {"name": name, "type": as_type, "depth": self._depth + 1, "start_ms": self._tl.now_ms(), "ms": None}
        if fields.get("model"):
            rec["model"] = fields["model"]
        self._tl.steps.append(rec)  # list.append is atomic in CPython: safe from the retrieval threads
        return RecordedObservation(child, self._tl, rec, self._depth + 1)

    def update(self, **fields) -> "RecordedObservation":
        rec = self._rec
        if rec is not None:
            if fields.get("model"):
                rec["model"] = fields["model"]
            usage = fields.get("usage_details")
            if usage:
                rec["tokens"] = int(sum(v for v in usage.values() if isinstance(v, (int, float))))
            cost = fields.get("cost_details")
            if cost and cost.get("total") is not None:
                rec["cost_usd"] = cost["total"]
            if fields.get("level") in ("WARNING", "ERROR"):
                rec["level"] = fields["level"]
                message = str(fields.get("status_message", ""))
                # The browser sees this. An error keeps only its type ("ServiceUnavailableError"): provider messages
                # can hold internal details. Warnings are our own text ("2 quotes not found").
                rec["status"] = message.split(":", 1)[0][:80] if fields["level"] == "ERROR" else message[:200]
        self._obs.update(**fields)
        return self

    def end(self, *args, **kwargs) -> None:
        if self._rec is not None and self._rec["ms"] is None:
            self._rec["ms"] = round(self._tl.now_ms() - self._rec["start_ms"], 1)
        self._obs.end(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:  # trace_id, set_trace_as_public, ...
        return getattr(self._obs, name)
