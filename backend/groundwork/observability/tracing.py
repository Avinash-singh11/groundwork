"""Langfuse tracing: one trace per question, one child observation per pipeline step.

We create observations by hand (start_observation on a parent, then .end()), not with the
`with langfuse.start_as_current_observation(...)` form. The API streams from a generator that FastAPI resumes on
different worker threads, and the "current observation" form stores the parent in thread-local context, which
breaks when a generator moves between threads. Explicit parents work on any thread.

Keys come from the environment (LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL); the gateway import
loads .env first. Langfuse sends data in the background, so tracing adds no wait to the request.
"""
import os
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
