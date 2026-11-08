"""进程内滑动窗口限流与登录失败锁定。

实现要点：
- 键表有界（``RATE_LIMIT_MAX_KEYS``），并按 TTL 定期淘汰过期键，避免公网扫描
  产生大量唯一 IP/手机号导致内存无界增长；
- 计数只在单进程内有效。``uvicorn --workers>1`` 或多副本部署时，每个进程各自
  计数，实际限额会按进程数放大；启动期由 :func:`ensure_single_process` 直接拒绝，
  避免公测阶段限额被静默放大。多实例部署请改用 Redis 共享计数或网关限流
  （见 docs/api/10-auth.md §8）。
"""

from __future__ import annotations

import logging
import math
import os
import time
from collections import OrderedDict, deque

from app.core.config import settings

logger = logging.getLogger(__name__)

# 常见部署方式用来声明进程数的环境变量；命中第一个有效值即返回
_PROCESS_COUNT_ENV_KEYS = ("WEB_CONCURRENCY", "UVICORN_WORKERS", "GUNICORN_WORKERS")


def detect_process_count() -> int | None:
    """从部署环境变量推断 worker 数；无法推断时返回 None。"""
    for name in _PROCESS_COUNT_ENV_KEYS:
        raw = os.getenv(name, "").strip()
        if not raw:
            continue
        try:
            count = int(raw)
        except ValueError:
            continue
        if count > 0:
            return count
    return None


def ensure_single_process() -> None:
    """启动期硬性约束：公测阶段只允许单 worker，检测到多 worker 直接拒绝启动。

    限流、登录锁定、SQLite WAL 写锁都依赖单进程；多 worker 会放大限额并加剧
    `database is locked`，因此这里 fail-closed，而不是仅告警。
    """
    workers = detect_process_count()
    if workers is None or workers <= 1:
        return
    raise RuntimeError(
        f"检测到 {workers} 个 worker（WEB_CONCURRENCY / UVICORN_WORKERS / "
        "GUNICORN_WORKERS）：公测阶段只允许单进程运行。请将 worker 数设为 1 后重启；"
        "需要多实例部署时，先改用 Redis 共享限流并切换到数据库服务（MySQL）。"
    )


def warn_if_multi_process() -> None:
    """启动期告警：内存限流器无法在多个 worker / 副本之间共享计数。"""
    workers = detect_process_count()
    if workers is None or workers <= 1:
        return
    logger.warning(
        "检测到 %s 个 worker：当前限流与登录锁定为进程内实现，实际限额将放大到约 %s 倍，"
        "且重启后计数清零。多实例部署请改用 Redis 共享计数或网关限流"
        "（见 docs/api/10-auth.md §8）。",
        workers,
        workers,
    )


class SlidingWindowLimiter:
    """按 key 计数的滑动窗口：check() 返回 None 放行，否则返回建议的 Retry-After 秒数。

    键表同时受两个上限约束：
    - 数量上限：超过 ``max_keys`` 时按 LRU 淘汰最久未使用的键；
    - 时间上限：每隔 ``sweep_interval_seconds`` 清理一次所有已过窗口的键，
      即使该键之后不再被访问也会被移除。
    """

    def __init__(
        self,
        *,
        max_keys: int = 20000,
        sweep_interval_seconds: float = 60.0,
    ) -> None:
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        # 每个键在 check() 时使用的窗口长度，用于判断整个键是否已经过期
        self._windows: dict[str, int] = {}
        self._max_keys = max(1, max_keys)
        self._sweep_interval = max(0.0, sweep_interval_seconds)
        self._next_sweep = time.monotonic() + self._sweep_interval

    @property
    def key_count(self) -> int:
        """当前保有的键数量（观测/测试用）。"""
        return len(self._hits)

    def check(self, key: str, *, limit: int, window_seconds: int) -> int | None:
        now = time.monotonic()
        self._sweep_if_due(now)

        bucket = self._hits.get(key)
        if bucket is None:
            bucket = deque()
            self._hits[key] = bucket
        else:
            # LRU：活跃键移到末尾，淘汰时从头部开始
            self._hits.move_to_end(key)
        self._windows[key] = window_seconds

        while bucket and now - bucket[0] >= window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = math.ceil(window_seconds - (now - bucket[0]))
            return max(retry_after, 1)
        bucket.append(now)
        self._evict_if_needed()
        return None

    def sweep(self, now: float | None = None) -> None:
        """清理所有已过窗口或已空的键；也可由后台任务定时调用。"""
        current = time.monotonic() if now is None else now
        stale = [
            key
            for key, bucket in self._hits.items()
            if not bucket or current - bucket[-1] >= self._windows.get(key, 0)
        ]
        for key in stale:
            self._hits.pop(key, None)
            self._windows.pop(key, None)

    def _sweep_if_due(self, now: float) -> None:
        if now < self._next_sweep:
            return
        self._next_sweep = now + self._sweep_interval
        self.sweep(now)

    def _evict_if_needed(self) -> None:
        while len(self._hits) > self._max_keys:
            evicted, _ = self._hits.popitem(last=False)
            self._windows.pop(evicted, None)

    def reset(self) -> None:
        self._hits.clear()
        self._windows.clear()
        self._next_sweep = time.monotonic() + self._sweep_interval


class FailureTracker:
    """连续失败计数：达到阈值后锁定一段时间。

    与 :class:`SlidingWindowLimiter` 相同，失败记录与锁定条目都会过期淘汰，
    并对键数量设上限，避免攻击者用大量不同键把内存撑爆。
    """

    def __init__(
        self,
        *,
        max_keys: int = 20000,
        sweep_interval_seconds: float = 60.0,
    ) -> None:
        self._failures: OrderedDict[str, deque[float]] = OrderedDict()
        self._failure_windows: dict[str, int] = {}
        self._locked_until: OrderedDict[str, float] = OrderedDict()
        self._max_keys = max(1, max_keys)
        self._sweep_interval = max(0.0, sweep_interval_seconds)
        self._next_sweep = time.monotonic() + self._sweep_interval

    @property
    def key_count(self) -> int:
        """当前保有的失败计数键数量（观测/测试用）。"""
        return len(self._failures)

    @property
    def locked_key_count(self) -> int:
        """当前保有的锁定键数量（观测/测试用）。"""
        return len(self._locked_until)

    def locked_for(self, key: str) -> int | None:
        now = time.monotonic()
        self._sweep_if_due(now)
        until = self._locked_until.get(key)
        if until is None:
            return None
        remaining = math.ceil(until - now)
        if remaining <= 0:
            self._locked_until.pop(key, None)
            return None
        return max(remaining, 1)

    def record_failure(
        self,
        key: str,
        *,
        max_failures: int,
        window_seconds: int,
        lock_seconds: int,
    ) -> bool:
        """记录一次失败；达到阈值时上锁并返回 True。"""
        now = time.monotonic()
        self._sweep_if_due(now)

        bucket = self._failures.get(key)
        if bucket is None:
            bucket = deque()
            self._failures[key] = bucket
        else:
            self._failures.move_to_end(key)
        self._failure_windows[key] = window_seconds

        while bucket and now - bucket[0] >= window_seconds:
            bucket.popleft()
        bucket.append(now)
        if len(bucket) >= max_failures:
            self._locked_until[key] = now + lock_seconds
            bucket.clear()
            self._evict_if_needed()
            return True
        self._evict_if_needed()
        return False

    def sweep(self, now: float | None = None) -> None:
        """清理过期的失败记录与已解锁的条目；也可由后台任务定时调用。"""
        current = time.monotonic() if now is None else now
        stale_keys = [
            key
            for key, bucket in self._failures.items()
            if not bucket or current - bucket[-1] >= self._failure_windows.get(key, 0)
        ]
        for key in stale_keys:
            self._failures.pop(key, None)
            self._failure_windows.pop(key, None)

        expired_locks = [key for key, until in self._locked_until.items() if until <= current]
        for key in expired_locks:
            self._locked_until.pop(key, None)

    def _sweep_if_due(self, now: float) -> None:
        if now < self._next_sweep:
            return
        self._next_sweep = now + self._sweep_interval
        self.sweep(now)

    def _evict_if_needed(self) -> None:
        while len(self._failures) > self._max_keys:
            evicted, _ = self._failures.popitem(last=False)
            self._failure_windows.pop(evicted, None)
        while len(self._locked_until) > self._max_keys:
            self._locked_until.popitem(last=False)

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)
        self._failure_windows.pop(key, None)
        self._locked_until.pop(key, None)

    def reset_all(self) -> None:
        self._failures.clear()
        self._failure_windows.clear()
        self._locked_until.clear()


login_ip_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
register_ip_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
verification_ip_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
# 学号直注：按 IP 与学号哈希分别限流（学号为可枚举标识，防批量探测）
student_id_ip_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
student_id_attempt_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
team_application_ip_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
# 名额状态查询：公开只读、独立限额，避免被高频刷而消耗数据库计数
registration_status_ip_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
# 用户反馈：IP 与登录用户双窗口（游客只走更严格的 IP 窗口）
feedback_ip_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
feedback_user_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
# 资料需求反馈：按登录用户限流，防刷；同岗位 24h 去重由业务层负责
learning_request_user_limiter = SlidingWindowLimiter(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)
login_failures = FailureTracker(
    max_keys=settings.rate_limit_max_keys,
    sweep_interval_seconds=settings.rate_limit_sweep_interval_seconds,
)


def reset_all_limiters() -> None:
    """测试用：清空所有内存计数。"""
    login_ip_limiter.reset()
    register_ip_limiter.reset()
    verification_ip_limiter.reset()
    student_id_ip_limiter.reset()
    student_id_attempt_limiter.reset()
    team_application_ip_limiter.reset()
    registration_status_ip_limiter.reset()
    learning_request_user_limiter.reset()
    feedback_ip_limiter.reset()
    feedback_user_limiter.reset()
    login_failures.reset_all()
