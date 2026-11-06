"""用户维度用量控制：按日统计调用次数与 token，超限拒绝在线模型调用。

说明：进程内计数适合单实例比赛部署；多实例需改为数据库或 Redis。
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime

from .config import AISettings


def estimate_tokens(text: str) -> int:
    """保守估算：中文约 2 字符 ≈ 1 token；不引入 tokenizer 依赖。"""

    return max(1, len(text) // 2 + 1)


@dataclass
class UsageSnapshot:
    calls: int = 0
    tokens: int = 0


@dataclass
class QuotaDecision:
    allowed: bool
    reason: str | None = None
    calls_used: int = 0
    tokens_used: int = 0


@dataclass
class _Bucket:
    day: str
    calls: int = 0
    tokens: int = 0


@dataclass
class UsageTracker:
    _buckets: dict[str, _Bucket] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @staticmethod
    def _today() -> str:
        return datetime.now(UTC).date().isoformat()

    def reserve(
        self, user_id: str | None, estimated_tokens: int, settings: AISettings
    ) -> QuotaDecision:
        """在调用前预占一次调用与预估 token；返回是否放行。"""

        if not user_id:
            return QuotaDecision(allowed=True)
        today = self._today()
        with self._lock:
            bucket = self._buckets.get(user_id)
            if bucket is None or bucket.day != today:
                bucket = _Bucket(day=today)
                self._buckets[user_id] = bucket
            if settings.max_calls_per_user_day and bucket.calls >= settings.max_calls_per_user_day:
                return QuotaDecision(False, "daily_call_limit", bucket.calls, bucket.tokens)
            if (
                settings.max_tokens_per_user_day
                and bucket.tokens + estimated_tokens > settings.max_tokens_per_user_day
            ):
                return QuotaDecision(False, "daily_token_limit", bucket.calls, bucket.tokens)
            bucket.calls += 1
            bucket.tokens += estimated_tokens
            return QuotaDecision(True, calls_used=bucket.calls, tokens_used=bucket.tokens)

    def settle(self, user_id: str | None, estimated_tokens: int, actual_tokens: int) -> None:
        """调用结束后按实际 token 修正预占值。"""

        if not user_id:
            return
        today = self._today()
        with self._lock:
            bucket = self._buckets.get(user_id)
            if bucket is None or bucket.day != today:
                return
            bucket.tokens = max(0, bucket.tokens - estimated_tokens + max(actual_tokens, 0))

    def snapshot(self, user_id: str) -> UsageSnapshot:
        with self._lock:
            bucket = self._buckets.get(user_id)
            if bucket is None or bucket.day != self._today():
                return UsageSnapshot()
            return UsageSnapshot(calls=bucket.calls, tokens=bucket.tokens)
