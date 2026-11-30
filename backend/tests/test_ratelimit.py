"""Rate limiter with a fake clock: sliding windows, retry times, forgetting old visitors.
Run: python -I -m pytest backend/tests -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/, so `groundwork` imports under python -I
from groundwork.api.ratelimit import DAY, HOUR, RateLimiter  # noqa: E402


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def test_per_ip_limit_and_sliding_window():
    c = Clock()
    rl = RateLimiter(per_ip_per_hour=2, per_day=0, clock=c)
    assert rl.check("1.1.1.1") is None
    c.t += 600
    assert rl.check("1.1.1.1") is None
    r = rl.check("1.1.1.1")
    assert r is not None and r.retry_after_s == 3000  # first question was 600 s ago: free again in 3,000 s
    assert "50 minutes" in r.message
    assert rl.check("2.2.2.2") is None  # another visitor is not affected
    c.t += 3000
    assert rl.check("1.1.1.1") is None  # the first question has left the one-hour window


def test_rejections_are_not_counted():
    c = Clock()
    rl = RateLimiter(per_ip_per_hour=1, per_day=0, clock=c)
    assert rl.check("ip") is None
    for _ in range(5):
        assert rl.check("ip") is not None
    c.t += HOUR
    assert rl.check("ip") is None  # retries did not push the wait further out


def test_daily_limit_is_site_wide():
    c = Clock()
    rl = RateLimiter(per_ip_per_hour=0, per_day=3, clock=c)
    for ip in ["a", "b", "c"]:
        assert rl.check(ip) is None
    r = rl.check("d")
    assert r is not None and "daily limit of 3" in r.message and r.retry_after_s == int(DAY)
    c.t += DAY
    assert rl.check("d") is None


def test_zero_means_no_limit_and_old_visitors_are_forgotten():
    c = Clock()
    rl = RateLimiter(per_ip_per_hour=0, per_day=0, clock=c)
    assert all(rl.check("ip") is None for _ in range(1000))
    rl = RateLimiter(per_ip_per_hour=5, per_day=0, clock=c)
    for i in range(100):
        rl.check(f"10.0.0.{i}")
    c.t += HOUR + 1
    rl.check("new")
    assert list(rl._by_ip) == ["new"]  # memory does not grow with every visitor ever seen
