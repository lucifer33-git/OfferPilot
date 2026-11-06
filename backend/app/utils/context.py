"""请求上下文与时间工具。

- `request_id` 贯穿响应与日志，便于联调排障。
- 统一使用带 +08:00 偏移的时间用于响应展示；内部存储使用 UTC。
"""

from __future__ import annotations

from contextvars import ContextVar
from datetime import UTC, datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))
_request_id: ContextVar[str] = ContextVar("request_id", default="-")


def set_request_id(value: str) -> None:
    _request_id.set(value)


def get_request_id() -> str:
    return _request_id.get()


def utcnow() -> datetime:
    """当前 UTC 时间（naive，用于数据库存储与比较）。"""
    return datetime.now(UTC).replace(tzinfo=None)


def iso_now(value: datetime | None = None) -> str:
    """RFC 3339 字符串（CST 偏移），与接口契约示例一致。"""
    moment = value or datetime.now(UTC)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(CST).isoformat(timespec="seconds")


def start_of_today_cst() -> datetime:
    """今日 00:00（CST）对应的 UTC naive 时间，用于按自然日统计配额。"""
    now = datetime.now(CST)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(UTC).replace(tzinfo=None)
