"""进程内滑动窗口限流与登录失败锁定。

限制：仅在单进程内有效。多实例部署前必须替换为 Redis 实现
（见 docs/api/10-auth.md §8），否则限额会按实例数放大。
"""

from __future__ import annotations

import math
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    """按 key 计数的滑动窗口：check() 返回 None 放行，否则返回建议的 Retry-After 秒数。"""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, *, limit: int, window_seconds: int) -> int | None:
        now = time.monotonic()
        bucket = self._hits[key]
        while bucket and now - bucket[0] >= window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = math.ceil(window_seconds - (now - bucket[0]))
            return max(retry_after, 1)
        bucket.append(now)
        return None

    def reset(self) -> None:
        self._hits.clear()


class FailureTracker:
    """连续失败计数：达到阈值后锁定一段时间。"""

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._locked_until: dict[str, float] = {}

    def locked_for(self, key: str) -> int | None:
        until = self._locked_until.get(key)
        if until is None:
            return None
        remaining = math.ceil(until - time.monotonic())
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
        bucket = self._failures[key]
        while bucket and now - bucket[0] >= window_seconds:
            bucket.popleft()
        bucket.append(now)
        if len(bucket) >= max_failures:
            self._locked_until[key] = now + lock_seconds
            bucket.clear()
            return True
        return False

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)
        self._locked_until.pop(key, None)

    def reset_all(self) -> None:
        self._failures.clear()
        self._locked_until.clear()


login_ip_limiter = SlidingWindowLimiter()
register_ip_limiter = SlidingWindowLimiter()
verification_ip_limiter = SlidingWindowLimiter()
# 学号直注：按 IP 与学号哈希分别限流（学号为可枚举标识，防批量探测）
student_id_ip_limiter = SlidingWindowLimiter()
student_id_attempt_limiter = SlidingWindowLimiter()
login_failures = FailureTracker()


def reset_all_limiters() -> None:
    """测试用：清空所有内存计数。"""
    login_ip_limiter.reset()
    register_ip_limiter.reset()
    verification_ip_limiter.reset()
    student_id_ip_limiter.reset()
    student_id_attempt_limiter.reset()
    login_failures.reset_all()
