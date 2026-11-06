"""技术前沿管线共用：路径、时间解析与 GitHub 条目归一化。

约束：
- 只处理 GitHub 仓库级公开字段，不读取/保存 owner 联系方式、贡献者等个人信息；
- 时间统一转成 UTC naive 后入库，快照展示时间用 +08:00；
- 归一化函数对缺失字段返回 None 或空值，不用占位文案伪造简介/语言。
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_ROOT / "data" / "tech_frontier"
DEFAULT_CACHE_DIR = DATA_DIR / "cache"
DEFAULT_STUB_FILE = DATA_DIR / "stub_repos.json"
DEFAULT_SNAPSHOT_FILE = DATA_DIR / "snapshots" / "latest.json"
CST = timezone(timedelta(hours=8))
UNKNOWN_LANGUAGE = "未标注"


def utcnow() -> datetime:
    """当前 UTC 时间（naive，入库口径）。"""
    return datetime.now(UTC).replace(tzinfo=None)


def parse_github_time(value: Any, *, field: str = "时间") -> datetime | None:
    """解析 GitHub ISO 时间（`Z` 或带偏移）→ UTC naive；空值返回 None。"""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        moment = value
    else:
        raw = str(value).strip()
        if not raw:
            return None
        try:
            moment = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"{field} 不是合法 ISO 时间：{raw}") from exc
    if moment.tzinfo is None:
        raise ValueError(f"{field} 缺少时区偏移，拒绝导入：{value}")
    return moment.astimezone(UTC).replace(tzinfo=None)


def parse_collected_at(value: Any) -> datetime:
    """快照采集时间：必须带时区；缺失时退回当前 UTC 时间。"""
    if value is None or value == "":
        return utcnow()
    parsed = parse_github_time(value, field="fetched_at")
    if parsed is None:
        raise ValueError("fetched_at 为空，拒绝导入")
    return parsed


def iso_cst(value: datetime | None) -> str | None:
    """UTC naive → RFC 3339（+08:00），与项目接口展示口径一致。"""
    if value is None:
        return None
    moment = value.replace(tzinfo=UTC) if value.tzinfo is None else value
    return moment.astimezone(CST).isoformat(timespec="seconds")


def load_json_file(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError(f"JSON 根节点必须是对象：{path}")
    return payload


def _clean_topics(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    return sorted({str(item).strip() for item in raw if str(item).strip()})


def normalize_item(
    raw: dict[str, Any],
    *,
    collected_at: datetime,
    source: str,
) -> dict[str, Any] | None:
    """GitHub Search 条目 / 快照条目 → 模型字段；缺少仓库 id 或名称返回 None。"""
    repo_id_raw = raw.get("repo_id") if raw.get("repo_id") is not None else raw.get("id")
    try:
        repo_id = int(repo_id_raw)
    except (TypeError, ValueError):
        return None
    if repo_id <= 0:
        return None

    full_name = str(raw.get("full_name") or "").strip()
    if not full_name:
        return None

    owner_raw = raw.get("owner")
    if isinstance(owner_raw, dict):
        owner_raw = owner_raw.get("login")
    owner = str(owner_raw or full_name.split("/")[0]).strip()
    name = str(raw.get("name") or full_name.split("/")[-1]).strip()

    language_raw = raw.get("primary_language") or raw.get("language")
    primary_language = str(language_raw).strip() if language_raw else None

    stars_raw = raw.get("stars")
    if stars_raw is None:
        stars_raw = raw.get("stargazers_count")
    try:
        stars = max(0, int(stars_raw)) if stars_raw is not None else 0
    except (TypeError, ValueError):
        stars = 0

    description_raw = raw.get("description")
    description = str(description_raw).strip() if description_raw else None

    return {
        "repo_id": repo_id,
        "full_name": full_name,
        "name": name,
        "owner": owner,
        "primary_language": primary_language,
        "stars": stars,
        "topics": _clean_topics(raw.get("topics")),
        "description": description,
        "repo_created_at": parse_github_time(
            raw.get("repo_created_at", raw.get("created_at")), field="created_at"
        ),
        "pushed_at": parse_github_time(raw.get("pushed_at"), field="pushed_at"),
        "collected_at": collected_at,
        "source": str(raw.get("source") or source),
    }


def normalize_document(
    document: dict[str, Any],
    *,
    limit: int | None = None,
) -> tuple[list[dict[str, Any]], datetime, str, int]:
    """快照 JSON → (归一化行, 采集时间, 默认来源, 原始条目数)。

    同一仓库 id 在文档内重复时保留最后一条；`limit` 在归一化前截断原始条目。
    """
    source = str(document.get("source") or "stub")
    collected_at = parse_collected_at(
        document.get("fetched_at") or document.get("collected_at")
    )
    raw_items = document.get("items") or []
    if not isinstance(raw_items, list):
        raise ValueError("items 必须是数组")
    raw_total = len(raw_items)
    selected = raw_items[:limit] if limit is not None else raw_items

    by_id: dict[int, dict[str, Any]] = {}
    for raw in selected:
        if not isinstance(raw, dict):
            continue
        normalized = normalize_item(raw, collected_at=collected_at, source=source)
        if normalized is None:
            continue
        by_id[normalized["repo_id"]] = normalized
    return list(by_id.values()), collected_at, source, raw_total


def aggregate_rows(
    rows: list[dict[str, Any]],
    *,
    reference_time: datetime,
    window_days: int = 30,
    top_n: int = 10,
) -> dict[str, Any]:
    """语言 / topic Top N 与近 30 天新增仓库数（基于导入批次，不跨批累加）。"""
    languages = Counter(row.get("primary_language") or UNKNOWN_LANGUAGE for row in rows)
    topics: Counter[str] = Counter()
    for row in rows:
        topics.update(row.get("topics") or [])

    threshold = reference_time - timedelta(days=window_days)
    new_repos_30d = sum(
        1
        for row in rows
        if row.get("repo_created_at") is not None
        and row["repo_created_at"] >= threshold
    )
    return {
        "languages": [
            {"name": name, "repo_count": count}
            for name, count in languages.most_common(top_n)
        ],
        "topics": [
            {"name": name, "repo_count": count}
            for name, count in topics.most_common(top_n)
        ],
        "new_repos_30d": new_repos_30d,
        "threshold": iso_cst(threshold),
    }


__all__ = [
    "BACKEND_ROOT",
    "CST",
    "DATA_DIR",
    "DEFAULT_CACHE_DIR",
    "DEFAULT_SNAPSHOT_FILE",
    "DEFAULT_STUB_FILE",
    "UNKNOWN_LANGUAGE",
    "aggregate_rows",
    "iso_cst",
    "load_json_file",
    "normalize_document",
    "normalize_item",
    "parse_collected_at",
    "parse_github_time",
    "utcnow",
]
