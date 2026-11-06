"""岗位市场聚合查询：多维统计、样本量、采集时间与来源说明。

数据来源优先级：
1. `job_market_stats` 聚合表（由 `scripts/import_market_stats.py` 从岗位样本导入）；
2. 聚合表为空时回退到 `jobs` 实时查询，保证本地/演示环境不会出现空看板。

聚合表按「维度 + 维度取值」存储（`CITY` / `JOB_TYPE` / `IDENTITY` / `EDUCATION` /
`MAJOR` / `SKILL`）。不同维度不可相加：城市维度各行之和等于样本总量；专业与技能为
一岗多值统计，占比之和可能超过 100%。

响应中统一附带 `market_meta`，前端必须展示：
- `sample_size` 样本量；
- `collected_at` 采集时间（UTC 存储，展示为 +08:00）；
- `source` / `source_note` 来源说明；
- `denominator` 占比分母与 `dimensions` 可用维度。
"""

from __future__ import annotations

from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Job, JobMarketStat
from app.utils.context import iso_now

Dimension = Literal[
    "city",
    "industry",
    "education",
    "job_type",
    "identity",
    "major",
    "skill",
]

DIMENSIONS = ("CITY", "JOB_TYPE", "IDENTITY", "EDUCATION", "MAJOR", "SKILL")
DIMENSION_ALIASES: dict[str, str] = {
    "city": "CITY",
    "industry": "INDUSTRY",
    "education": "EDUCATION",
    "job_type": "JOB_TYPE",
    "identity": "IDENTITY",
    "major": "MAJOR",
    "skill": "SKILL",
}
FALLBACK_DIMENSIONS = ("city", "industry", "education")


async def _latest_stats(db: AsyncSession) -> list[JobMarketStat]:
    latest = await db.scalar(select(func.max(JobMarketStat.stat_date)))
    if latest is None:
        return []
    return list(
        (
            await db.scalars(
                select(JobMarketStat).where(JobMarketStat.stat_date == latest)
            )
        ).all()
    )


def _rows(stats: list[JobMarketStat], dimension: str) -> list[JobMarketStat]:
    return sorted(
        (item for item in stats if item.dimension == dimension),
        key=lambda item: (-item.job_count, item.dimension_value),
    )


def _total_jobs(stats: list[JobMarketStat]) -> int:
    return sum(item.job_count for item in _rows(stats, "CITY"))


def _ratio(count: int, total: int) -> float | None:
    return round(count / total, 4) if total else None


def _items_from_stats(
    stats: list[JobMarketStat], dimension: str, limit: int
) -> list[dict]:
    total = _total_jobs(stats)
    return [
        {
            "key": item.dimension_value or "不限",
            "job_count": item.job_count,
            "sample_size": item.sample_size,
            "ratio": _ratio(item.job_count, total),
            "avg_salary_min": item.avg_salary_min,
            "avg_salary_max": item.avg_salary_max,
        }
        for item in _rows(stats, dimension)[:limit]
    ]


async def _jobs_fallback_meta(db: AsyncSession, sample_size: int | None) -> dict:
    total = sample_size
    if total is None:
        total = (
            await db.scalar(select(func.count()).select_from(Job).where(Job.status == "PUBLISHED"))
        ) or 0
    collected_at = await db.scalar(
        select(func.max(Job.updated_at)).where(Job.status == "PUBLISHED")
    )
    return {
        "sample_size": total,
        "collected_at": collected_at,
        "source": "jobs",
        "stat_date": None,
    }


async def market_meta(db: AsyncSession, sample_size: int | None = None) -> dict:
    """统一的采集元信息；`collected_at` 为 naive UTC datetime，由序列化层转 ISO。"""
    stats = await _latest_stats(db)
    if stats:
        sources = sorted({item.source for item in stats if item.source})
        total = _total_jobs(stats)
        available = sorted({item.dimension.lower() for item in stats})
        return {
            "sample_size": total,
            "collected_at": iso_now(max(item.collected_at for item in stats)),
            "source": ",".join(sources) or "dataset",
            "source_note": settings.job_dataset_source_note,
            "stat_date": max(item.stat_date for item in stats).isoformat(),
            "dimensions": available,
            "denominator": total,
            "notes": (
                "占比分母为样本总量；专业/技能为一岗多值统计，占比之和可能超过 100%；"
                "技能仅保留 Top 30"
            ),
        }

    fallback = await _jobs_fallback_meta(db, sample_size)
    return {
        "sample_size": fallback["sample_size"],
        "collected_at": iso_now(fallback["collected_at"]) if fallback["collected_at"] else None,
        "source": fallback["source"],
        "source_note": settings.job_dataset_source_note,
        "stat_date": fallback["stat_date"],
        "dimensions": list(FALLBACK_DIMENSIONS),
        "denominator": fallback["sample_size"],
        "notes": "聚合表为空，回退到 jobs 实时查询；仅城市/行业/学历维度可用",
    }


def _weighted_average(rows: list[JobMarketStat], field: str) -> int | None:
    numerator = 0.0
    denominator = 0
    for item in rows:
        value = getattr(item, field)
        weight = item.job_count or item.sample_size
        if value is None or weight <= 0:
            continue
        numerator += value * weight
        denominator += weight
    return round(numerator / denominator) if denominator else None


async def dashboard_metrics(db: AsyncSession) -> tuple[dict, dict]:
    """返回 (指标, 采集元信息)；有聚合表时优先使用聚合口径。"""
    stats = await _latest_stats(db)
    if stats:
        city_rows = _rows(stats, "CITY")
        total = _total_jobs(stats)
        industries = len(_rows(stats, "INDUSTRY"))
        skills = len(_rows(stats, "SKILL"))
        metrics = {
            "published_jobs": total,
            "companies": None,
            "cities": len({item.dimension_value for item in city_rows}),
            "industries": industries,
            "skills": skills,
            "average_salary": _weighted_average(city_rows, "avg_salary_max"),
            "sample_size": total,
        }
        return metrics, await market_meta(db)

    published = Job.status == "PUBLISHED"
    job_count = (await db.scalar(select(func.count()).select_from(Job).where(published))) or 0
    city_count = (
        await db.scalar(select(func.count(func.distinct(Job.city))).where(published))
    ) or 0
    industry_count = (
        await db.scalar(
            select(func.count(func.distinct(Job.industry_code))).where(
                published, Job.industry_code.is_not(None)
            )
        )
    ) or 0
    average_salary = await db.scalar(
        select(func.avg((Job.salary_min + Job.salary_max) / 2.0)).where(published)
    )
    metrics = {
        "published_jobs": job_count,
        "companies": None,
        "cities": city_count,
        "industries": industry_count,
        "skills": None,
        "average_salary": round(average_salary) if average_salary else None,
        "sample_size": job_count,
    }
    return metrics, await market_meta(db, job_count)


async def dashboard_breakdowns(db: AsyncSession, limit: int = 10) -> dict[str, list[dict]]:
    """一次取数，返回看板全部维度的分组（供 /dashboard 直接渲染）。"""
    stats = await _latest_stats(db)
    if not stats:
        return {}
    return {
        "city": _items_from_stats(stats, "CITY", limit),
        "job_type": _items_from_stats(stats, "JOB_TYPE", limit),
        "identity": _items_from_stats(stats, "IDENTITY", limit),
        "education": _items_from_stats(stats, "EDUCATION", limit),
        "major": _items_from_stats(stats, "MAJOR", limit),
        "skill": _items_from_stats(stats, "SKILL", limit),
    }


async def market_breakdown(db: AsyncSession, dimension: Dimension, limit: int) -> dict:
    """按城市 / 岗位类型 / 身份 / 专业 / 学历 / 技能聚合，供看板图表使用。"""
    stats = await _latest_stats(db)
    dimension_code = DIMENSION_ALIASES[dimension]
    if stats:
        return {
            "dimension": dimension,
            "items": _items_from_stats(stats, dimension_code, limit),
            "total": _total_jobs(stats),
            "market_meta": await market_meta(db),
        }

    if dimension not in FALLBACK_DIMENSIONS:
        return {
            "dimension": dimension,
            "items": [],
            "total": 0,
            "market_meta": await market_meta(db),
        }

    column = {
        "city": Job.city,
        "industry": Job.industry_code,
        "education": Job.education_required,
    }[dimension]
    rows = await db.execute(
        select(
            column,
            func.count(),
            func.avg(Job.salary_min),
            func.avg(Job.salary_max),
        )
        .where(Job.status == "PUBLISHED")
        .group_by(column)
        .order_by(func.count().desc())
        .limit(limit)
    )
    items = [
        {
            "key": key or "不限",
            "job_count": count,
            "sample_size": count,
            "ratio": None,
            "avg_salary_min": round(low) if low is not None else None,
            "avg_salary_max": round(high) if high is not None else None,
        }
        for key, count, low, high in rows
    ]
    return {
        "dimension": dimension,
        "items": items,
        "total": sum(item["job_count"] for item in items),
        "market_meta": await market_meta(db),
    }


__all__ = [
    "DIMENSION_ALIASES",
    "DIMENSIONS",
    "Dimension",
    "dashboard_breakdowns",
    "dashboard_metrics",
    "market_breakdown",
    "market_meta",
]
