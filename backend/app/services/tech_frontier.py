"""技术前沿动态聚合查询：语言 Top N、topic Top N、近 30 天新增仓库数与代表条目。

口径：
- 分母为当前表内全部仓库快照数（`sample_size`）；
- 语言分布按每条仓库的 `primary_language` 计数，缺失归为「未标注」；
- topic 为一仓多值，`repo_count` 可重复计入，因此占比之和可能超过 100%；
- `new_repos_30d` 以最新快照时间为基准向前 30 天，统计 GitHub 仓库创建时间
  (`repo_created_at`) 落在窗口内的数量，不按导入时间估算；
- 代表条目只返回仓库名、语言、star、简介四项，不返回 URL，也不引导投递。
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import TechFrontierRepo
from app.utils.context import iso_now

UNKNOWN_LANGUAGE = "未标注"


def _ratio(count: int, total: int) -> float | None:
    return round(count / total, 4) if total else None


def _source_note(sources: list[str]) -> str:
    notes: list[str] = []
    if "stub" in sources:
        notes.append("包含离线桩数据，仅用于测试/演示，不代表实时 GitHub 数据")
    if "github_snapshot" in sources:
        notes.append("包含 GitHub 公开仓库固定快照（非实时），刷新时间见 refreshed_at")
    if "github_cache" in sources:
        notes.append("包含本地缓存数据（在线刷新失败后的降级结果）")
    if "github_partial" in sources:
        notes.append("包含部分分页数据（后续分页抓取失败）")
    if "github" in sources:
        notes.append(settings.tech_frontier_source_note)
    return "；".join(notes) or settings.tech_frontier_source_note


def _empty_payload(page: int, page_size: int, top_n: int, window_days: int) -> dict:
    return {
        "refreshed_at": None,
        "window_days": window_days,
        "new_repos_since": None,
        "source": "none",
        "source_note": "技术前沿数据尚未导入；可运行 scripts/import_tech_frontier.py 导入固定快照",
        "sample_size": 0,
        "top_n": top_n,
        "aggregates": {"languages": [], "topics": [], "new_repos_30d": 0},
        "items": [],
        "page": page,
        "page_size": page_size,
        "total": 0,
        "has_next": False,
    }


async def _topic_rows(db: AsyncSession, total: int, top_n: int) -> list[dict]:
    topic_values = (await db.scalars(select(TechFrontierRepo.topics))).all()
    counter: Counter[str] = Counter()
    for values in topic_values:
        if isinstance(values, list):
            counter.update(item for item in values if isinstance(item, str) and item)
    return [
        {"name": name, "repo_count": count, "ratio": _ratio(count, total)}
        for name, count in counter.most_common(top_n)
    ]


async def tech_frontier_overview(
    db: AsyncSession,
    *,
    page: int,
    page_size: int,
    top_n: int,
) -> dict:
    window_days = settings.tech_frontier_window_days
    total = int(
        (await db.scalar(select(func.count()).select_from(TechFrontierRepo))) or 0
    )
    if total == 0:
        return _empty_payload(page, page_size, top_n, window_days)

    refreshed_at: datetime | None = await db.scalar(
        select(func.max(TechFrontierRepo.collected_at))
    )
    sources = sorted(
        {
            source
            for source in (
                await db.scalars(select(TechFrontierRepo.source).distinct())
            ).all()
            if source
        }
    )

    language_rows = (
        await db.execute(
            select(TechFrontierRepo.primary_language, func.count(TechFrontierRepo.id))
            .group_by(TechFrontierRepo.primary_language)
            .order_by(
                func.count(TechFrontierRepo.id).desc(),
                TechFrontierRepo.primary_language.asc(),
            )
            .limit(top_n)
        )
    ).all()
    languages = [
        {
            "name": language or UNKNOWN_LANGUAGE,
            "repo_count": count,
            "ratio": _ratio(count, total),
        }
        for language, count in language_rows
    ]

    topics = await _topic_rows(db, total, top_n)

    threshold = (
        refreshed_at - timedelta(days=window_days)
        if refreshed_at is not None
        else None
    )
    if threshold is not None:
        new_repos_30d = int(
            (
                await db.scalar(
                    select(func.count())
                    .select_from(TechFrontierRepo)
                    .where(
                        TechFrontierRepo.repo_created_at.is_not(None),
                        TechFrontierRepo.repo_created_at >= threshold,
                    )
                )
            )
            or 0
        )
        new_repos_since = threshold.date().isoformat()
    else:
        new_repos_30d = 0
        new_repos_since = None

    rows = (
        await db.scalars(
            select(TechFrontierRepo)
            .order_by(
                TechFrontierRepo.stars.desc(), TechFrontierRepo.full_name.asc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return {
        "refreshed_at": iso_now(refreshed_at) if refreshed_at else None,
        "window_days": window_days,
        "new_repos_since": new_repos_since,
        "source": ",".join(sources) or "none",
        "source_note": _source_note(sources),
        "sample_size": total,
        "top_n": top_n,
        "aggregates": {
            "languages": languages,
            "topics": topics,
            "new_repos_30d": new_repos_30d,
        },
        "items": [
            {
                "repo_name": row.full_name,
                "language": row.primary_language,
                "stars": row.stars,
                "description": row.description,
            }
            for row in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


__all__ = ["UNKNOWN_LANGUAGE", "tech_frontier_overview"]
