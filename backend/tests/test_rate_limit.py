"""限流器内存淘汰与多 worker 启动告警测试（H2）。"""

from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest

from app.core import rate_limit as rl
from app.core.config import settings
from app.core.rate_limit import (
    FailureTracker,
    SlidingWindowLimiter,
    detect_process_count,
    ensure_single_process,
    warn_if_multi_process,
)


class FakeClock:
    """可手动推进的单调时钟，避免测试依赖真实等待。"""

    def __init__(self, value: float = 1000.0) -> None:
        self.value = value

    def monotonic(self) -> float:
        return self.value


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr(rl, "time", SimpleNamespace(monotonic=fake.monotonic))
    return fake


def _clear_worker_env(monkeypatch) -> None:
    for name in ("WEB_CONCURRENCY", "UVICORN_WORKERS", "GUNICORN_WORKERS"):
        monkeypatch.delenv(name, raising=False)


def test_sliding_window_drops_expired_keys_without_revisiting(clock):
    """过期键即使之后不再被访问，也会在下次清理时被移除。"""
    limiter = SlidingWindowLimiter(max_keys=100, sweep_interval_seconds=5)

    assert limiter.check("ip:1", limit=10, window_seconds=10) is None
    assert limiter.key_count == 1

    clock.value += 11
    assert limiter.check("ip:2", limit=10, window_seconds=10) is None
    # ip:1 的窗口已全部过期，清理后只应保留 ip:2
    assert limiter.key_count == 1


def test_sliding_window_is_bounded_by_max_keys(clock):
    """键数量超过上限时按 LRU 淘汰，内存不会随唯一 IP 增长。"""
    limiter = SlidingWindowLimiter(max_keys=2, sweep_interval_seconds=3600)

    for key in ("a", "b", "c"):
        limiter.check(key, limit=10, window_seconds=60)

    assert limiter.key_count == 2


def test_failure_tracker_expires_failures_and_locks(clock):
    """失败计数与锁定条目都会随 TTL 过期，不会长期滞留。"""
    tracker = FailureTracker(max_keys=100, sweep_interval_seconds=5)

    for _ in range(2):
        assert (
            tracker.record_failure(
                "k", max_failures=3, window_seconds=10, lock_seconds=30
            )
            is False
        )

    # 窗口过期后重新计数：第 3 次失败不应沿用已经过期的两次
    clock.value += 11
    assert (
        tracker.record_failure("k", max_failures=3, window_seconds=10, lock_seconds=30)
        is False
    )
    assert tracker.locked_for("k") is None

    tracker.record_failure("k", max_failures=3, window_seconds=10, lock_seconds=30)
    assert (
        tracker.record_failure("k", max_failures=3, window_seconds=10, lock_seconds=30)
        is True
    )
    assert tracker.locked_for("k") is not None

    clock.value += 31
    assert tracker.locked_for("k") is None
    assert tracker.locked_key_count == 0


def test_failure_tracker_is_bounded(clock):
    tracker = FailureTracker(max_keys=2, sweep_interval_seconds=3600)

    for key in ("a", "b", "c"):
        tracker.record_failure(key, max_failures=10, window_seconds=60, lock_seconds=60)

    assert tracker.key_count == 2


def test_warn_when_multiple_workers(monkeypatch, caplog):
    _clear_worker_env(monkeypatch)
    monkeypatch.setenv("WEB_CONCURRENCY", "4")

    assert detect_process_count() == 4
    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        warn_if_multi_process()

    assert "4 个 worker" in caplog.text
    assert "Redis" in caplog.text


def test_no_warning_for_single_worker(monkeypatch, caplog):
    _clear_worker_env(monkeypatch)
    monkeypatch.setenv("UVICORN_WORKERS", "1")

    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        warn_if_multi_process()

    assert caplog.text == ""


def test_startup_rejects_multiple_workers(monkeypatch):
    _clear_worker_env(monkeypatch)
    monkeypatch.setenv("WEB_CONCURRENCY", "4")

    with pytest.raises(RuntimeError, match="只允许单进程"):
        ensure_single_process()


def test_startup_allows_single_worker(monkeypatch):
    _clear_worker_env(monkeypatch)
    monkeypatch.setenv("UVICORN_WORKERS", "1")

    ensure_single_process()


def test_limiter_uses_configured_bounds():
    """全局限流器读取配置项，默认值不变（仍是进程内实现）。"""
    assert settings.rate_limit_max_keys == 20000
    assert settings.rate_limit_sweep_interval_seconds == 60
