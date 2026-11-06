"""技术前沿快照导入：按 GitHub 仓库 id 幂等 upsert，并产出批次聚合。

幂等规则：
- 以 `repo_id` 作为唯一键；已存在则更新 star / 语言 / topics / 简介等字段；
- 重复导入同一快照不会新增重复行；
- 导入完成后返回语言 Top N、topic Top N、近 30 天新增仓库数，供脚本输出与核对。
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import TechFrontierRepo
from scripts.tech_frontier.common import (
    aggregate_rows,
    iso_cst,
    normalize_document,
)

MODEL_FIELDS = (
    "full_name",
    "name",
    "owner",
    "primary_language",
    "stars",
    "topics",
    "description",
    "repo_created_at",
    "pushed_at",
    "collected_at",
    "source",
)


async def upsert_repos(
    session: AsyncSession, rows: list[dict[str, Any]]
) -> tuple[int, int]:
    """按 repo_id 更新/插入；返回 (新增数, 更新数)。"""
    if not rows:
        return 0, 0

    repo_ids = [row["repo_id"] for row in rows]
    existing = {
        item.repo_id: item
        for item in (
            await session.scalars(
                select(TechFrontierRepo).where(TechFrontierRepo.repo_id.in_(repo_ids))
            )
        ).all()
    }

    inserted = 0
    updated = 0
    for row in rows:
        item = existing.get(row["repo_id"])
        if item is None:
            item = TechFrontierRepo(
                id=str(uuid.uuid4()),
                repo_id=row["repo_id"],
            )
            session.add(item)
            existing[row["repo_id"]] = item
            inserted += 1
        else:
            updated += 1
        for field in MODEL_FIELDS:
            setattr(item, field, row[field])

    await session.commit()
    return inserted, updated


def _summary(
    *,
    rows: list[dict[str, Any]],
    source: str,
    collected_at: datetime,
    raw_total: int,
    limit: int | None,
    top_n: int,
    window_days: int,
    inserted: int | None,
    updated: int | None,
    total_in_db: int | None,
) -> dict[str, Any]:
    return {
        "source": source,
        "fetched_at": iso_cst(collected_at),
        "window_days": window_days,
        "limit": limit,
        "items_read": raw_total,
        "items_used": len(rows),
        "truncated": bool(limit is not None and raw_total > limit),
        "inserted": inserted,
        "updated": updated,
        "total_in_db": total_in_db,
        "aggregates": aggregate_rows(
            rows,
            reference_time=collected_at,
            window_days=window_days,
            top_n=top_n,
        ),
    }


async def import_document(
    session: AsyncSession,
    document: dict[str, Any],
    *,
    limit: int | None = None,
    top_n: int = 10,
    window_days: int = 30,
) -> dict[str, Any]:
    """导入固定快照 JSON，返回可打印的批次摘要。"""
    rows, collected_at, source, raw_total = normalize_document(document, limit=limit)
    inserted, updated = await upsert_repos(session, rows)
    total_in_db = int(
        (await session.scalar(select(func.count()).select_from(TechFrontierRepo))) or 0
    )
    return _summary(
        rows=rows,
        source=source,
        collected_at=collected_at,
        raw_total=raw_total,
        limit=limit,
        top_n=top_n,
        window_days=window_days,
        inserted=inserted,
        updated=updated,
        total_in_db=total_in_db,
    )


def dry_run_document(
    document: dict[str, Any],
    *,
    limit: int | None = None,
    top_n: int = 10,
    window_days: int = 30,
) -> dict[str, Any]:
    """只校验与聚合，不连接数据库；用于 `--dry-run` 和离线自检。"""
    rows, collected_at, source, raw_total = normalize_document(document, limit=limit)
    return _summary(
        rows=rows,
        source=source,
        collected_at=collected_at,
        raw_total=raw_total,
        limit=limit,
        top_n=top_n,
        window_days=window_days,
        inserted=None,
        updated=None,
        total_in_db=None,
    )


__all__ = [
    "MODEL_FIELDS",
    "dry_run_document",
    "import_document",
    "upsert_repos",
]
