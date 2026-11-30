"""Rate limits for the public /api/ask: questions per visitor per hour, and questions per day for the whole site.

Why: the answer model runs on a free Gemini key (~500 requests a day, shared with the dev-slice evals). Without a
cap, one script hitting the public link could use the whole day's quota in minutes.

How: sliding windows. Each accepted question stores its time; a new question is allowed only if fewer than the limit
fall inside the last hour (per IP) and the last 24 hours (site-wide). Only accepted questions are stored, so memory
stays small: at most `per_day` timestamps in total. Rejected questions are not counted, so a visitor who keeps
retrying is not locked out for longer.

In memory, one process: the API runs one uvicorn worker (backend/Dockerfile). A restart clears the counts, which is
acceptable for a demo. A shared store (Redis) would be needed with several workers or machines.
"""
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

HOUR = 3600.0
DAY = 86400.0


@dataclass
class Rejection:
    message: str  # shown to the user
    retry_after_s: int  # sent as the Retry-After header


class RateLimiter:
    """per_ip_per_hour or per_day = 0 turns that limit off."""

    def __init__(self, per_ip_per_hour: int, per_day: int, clock: Callable[[], float] = time.monotonic) -> None:
        self.per_ip_per_hour, self.per_day, self.clock = per_ip_per_hour, per_day, clock
        self._by_ip: dict[str, deque[float]] = {}
        self._all: deque[float] = deque()
        self._lock = threading.Lock()

    def check(self, ip: str) -> Rejection | None:
        """None = allowed (and counted). Otherwise the reason and how long to wait."""
        with self._lock:
            now = self.clock()
            _drop_older(self._all, now - DAY)
            for key in [k for k, q in self._by_ip.items() if not _drop_older(q, now - HOUR)]:
                del self._by_ip[key]  # visitors with nothing in the last hour: forget them
            mine = self._by_ip.get(ip, deque())

            if self.per_ip_per_hour and len(mine) >= self.per_ip_per_hour:
                wait = _wait(mine[0] + HOUR - now)
                return Rejection(f"Limit reached: {self.per_ip_per_hour} questions per hour per visitor. "
                                 f"Try again in {_minutes(wait)}.", wait)
            if self.per_day and len(self._all) >= self.per_day:
                wait = _wait(self._all[0] + DAY - now)
                return Rejection(f"The demo's daily limit of {self.per_day} questions is used up (free model quota). "
                                 f"Try again in {_minutes(wait)}.", wait)

            mine.append(now)
            self._by_ip[ip] = mine
            self._all.append(now)
            return None


def _drop_older(q: deque[float], cutoff: float) -> int:
    while q and q[0] <= cutoff:
        q.popleft()
    return len(q)


def _wait(seconds: float) -> int:
    return max(1, int(seconds + 0.999))


def _minutes(seconds: int) -> str:
    m = (seconds + 59) // 60
    return "1 minute" if m == 1 else f"{m} minutes"
