"""调用日志与指标：只记录元数据，不记录提示词、输出正文或密钥。

日志字段固定，便于接入现有 `tool_call_log` 或后续日志平台。
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from collections import deque
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Status = Literal["success", "degraded", "failed"]
SOURCE_TIERS = ("precomputed", "llm", "template")


def input_hash(payload: Any) -> str:
    """对规范化输入取哈希，用于缓存键与日志关联；不含原文。"""

    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass
class CallLog:
    chain: str
    prompt_version: str
    provider: str
    model: str
    source_tier: str
    input_hash: str
    prompt_chars: int
    output_chars: int
    latency_ms: int
    attempts: int
    status: Status
    cache_hit: bool = False
    degrade_reason: str | None = None
    error_kind: str | None = None
    injection_flags: tuple[str, ...] = ()
    request_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["injection_flags"] = list(self.injection_flags)
        return payload


class CallLogger:
    """输出单行结构化日志；字段中不含用户文本。"""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger("offerpilot.ai")

    def record(self, log: CallLog) -> None:
        self._logger.info(
            "ai_call %s",
            json.dumps(log.as_dict(), ensure_ascii=False, separators=(",", ":")),
        )


@dataclass
class MetricsSnapshot:
    calls: int
    success: int
    degraded: int
    failed: int
    cache_hits: int
    failure_rate: float
    avg_latency_ms: float
    p95_latency_ms: int


@dataclass
class Metrics:
    """进程内指标；单实例 MVP 足够，多实例请改为 Prometheus/Redis。"""

    _latencies: deque[int] = field(default_factory=lambda: deque(maxlen=500))
    calls: int = 0
    success: int = 0
    degraded: int = 0
    failed: int = 0
    cache_hits: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record(self, *, status: Status, latency_ms: int, cache_hit: bool) -> None:
        with self._lock:
            self.calls += 1
            self._latencies.append(max(latency_ms, 0))
            if cache_hit:
                self.cache_hits += 1
            if status == "success":
                self.success += 1
            elif status == "degraded":
                self.degraded += 1
            else:
                self.failed += 1

    def snapshot(self) -> MetricsSnapshot:
        with self._lock:
            latencies = sorted(self._latencies)
            calls = self.calls
            avg = sum(latencies) / len(latencies) if latencies else 0.0
            p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0
            failed_rate = ((self.degraded + self.failed) / calls) if calls else 0.0
            return MetricsSnapshot(
                calls=calls,
                success=self.success,
                degraded=self.degraded,
                failed=self.failed,
                cache_hits=self.cache_hits,
                failure_rate=round(failed_rate, 4),
                avg_latency_ms=round(avg, 1),
                p95_latency_ms=p95,
            )

    def reset(self) -> None:
        with self._lock:
            self._latencies.clear()
            self.calls = self.success = self.degraded = self.failed = self.cache_hits = 0


METRICS = Metrics()
