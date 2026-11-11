"""更新日志接口：公开只读，版本数据由仓库内 JSON 文件驱动。

发版时只改 `app/data/changelog.json`，不建表、不写迁移；
文件缺失或格式损坏时返回空列表并告警，不阻断前端渲染。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Response

from app.core.errors import success

logger = logging.getLogger("app.changelog")

router = APIRouter(prefix="/changelog", tags=["更新日志"])

_DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "changelog.json"
_ENTRY_TYPES = {"feature", "fix", "improvement"}

# 以文件 mtime 为缓存键：同进程内避免每次请求重复解析
_cache: tuple[float, dict] | None = None


def _normalise(raw: object) -> dict:
    """过滤结构不合法的条目；按 `released_at` 倒序。"""
    data = raw if isinstance(raw, dict) else {}
    items: list[dict] = []
    for item in data.get("items") or []:
        if not isinstance(item, dict):
            continue
        version = str(item.get("version") or "").strip()
        if not version:
            continue
        entries = [
            {"type": entry["type"], "text": str(entry.get("text") or "").strip()}
            for entry in (item.get("entries") or [])
            if isinstance(entry, dict)
            and entry.get("type") in _ENTRY_TYPES
            and str(entry.get("text") or "").strip()
        ]
        items.append(
            {
                "version": version,
                "title": str(item.get("title") or "").strip(),
                "released_at": str(item.get("released_at") or "").strip(),
                "entries": entries,
            }
        )
    items.sort(key=lambda entry: entry["released_at"], reverse=True)
    latest = str(data.get("latest_version") or "").strip()
    return {
        "latest_version": latest or (items[0]["version"] if items else None),
        "items": items,
    }


def _load() -> dict:
    global _cache
    try:
        mtime = _DATA_FILE.stat().st_mtime
    except OSError:
        logger.warning("更新日志文件缺失 path=%s", _DATA_FILE)
        return {"latest_version": None, "items": []}
    if _cache is not None and _cache[0] == mtime:
        return _cache[1]
    try:
        payload = _normalise(json.loads(_DATA_FILE.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        logger.warning("更新日志文件解析失败 path=%s", _DATA_FILE, exc_info=True)
        return {"latest_version": None, "items": []}
    _cache = (mtime, payload)
    return payload


@router.get("", summary="更新日志（公开只读）")
async def read_changelog(response: Response):
    # 版本内容低频变化，允许浏览器缓存 5 分钟
    response.headers["Cache-Control"] = "public, max-age=300"
    return success(_load())
