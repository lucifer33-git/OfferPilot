"""岗位市场聚合查询：样本量、采集时间与来源说明。

数据来源优先级：
1. `job_market_stats` 聚合表（由外部采集链路导入，统计口径稳定）；
2. 聚合表为空时回退到 `jobs` 实时查询，保证本地/演示环境不会出现空看板。

响应中统一附带 `market_meta`，前端必须展示：
- `sample_size` 样本量；
- `collected_at` 采集时间（UTC 存储，展示为 +08:00）；
- `source` / `source_note` 来源说明。
"""

from __future__ import annotations

from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Job, JobMarketStat
from app.utils.context import iso_now

Dimension = Literal["city", "industry", "education"]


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
        return {
            "sample_size": sum(item.sample_size for item in stats),
            "collected_at": iso_now(max(item.collected_at for item in stats)),
            "source": ",".join(sources) or "dataset",
            "source_note": settings.job_dataset_source_note,
            "stat_date": max(item.stat_date for item in stats).isoformat(),
        }

    fallback = await _jobs_fallback_meta(db, sample_size)
    return {
        "sample_size": fallback["sample_size"],
        "collected_at": iso_now(fallback["collected_at"]) if fallback["collected_at"] else None,
        "source": fallback["source"],
        "source_note": settings.job_dataset_source_note,
        "stat_date": fallback["stat_date"],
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
        cities = {item.city for item in stats if item.city}
        industries = {item.industry_code for item in stats if item.industry_code}
        skills: set[str] = set()
        for item in stats:
            for skill in item.top_skills or []:
                name = skill.get("name") if isinstance(skill, dict) else None
                if name:
                    skills.add(name)
        metrics = {
            "published_jobs": sum(item.job_count for item in stats),
            "companies": None,
            "cities": len(cities),
            "industries": len(industries),
            "skills": len(skills),
            "average_salary": _weighted_average(stats, "avg_salary_max"),
            "sample_size": sum(item.sample_size for item in stats),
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


async def market_breakdown(db: AsyncSession, dimension: Dimension, limit: int) -> dict:
    """按城市 / 行业 / 学历做聚合，供看板图表使用。"""
    stats = await _latest_stats(db)
    if stats:
        key_field = {
            "city": "city",
            "industry": "industry_code",
            "education": "education_required",
        }[dimension]
        grouped: dict[str, dict] = {}
        for item in stats:
            key = getattr(item, key_field) or "不限"
            bucket = grouped.setdefault(
                key,
                {"key": key, "job_count": 0, "sample_size": 0, "salary_min": 0, "salary_max": 0},
            )
            bucket["job_count"] += item.job_count
            bucket["sample_size"] += item.sample_size
            bucket["salary_min"] += (item.avg_salary_min or 0) * max(item.job_count, 1)
            bucket["salary_max"] += (item.avg_salary_max or 0) * max(item.job_count, 1)
        weights = {key: max(bucket["job_count"], 1) for key, bucket in grouped.items()}
        items = [
            {
                "key": bucket["key"],
                "job_count": bucket["job_count"],
                "sample_size": bucket["sample_size"],
                "avg_salary_min": round(bucket["salary_min"] / weights[bucket["key"]]),
                "avg_salary_max": round(bucket["salary_max"] / weights[bucket["key"]]),
            }
            for bucket in grouped.values()
        ]
        items.sort(key=lambda row: (-row["job_count"], row["key"]))
        return {
            "dimension": dimension,
            "items": items[:limit],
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
            "avg_salary_min": round(low) if low is not None else None,
            "avg_salary_max": round(high) if high is not None else None,
        }
        for key, count, low, high in rows
    ]
    return {"dimension": dimension, "items": items, "market_meta": await market_meta(db)}


__all__ = ["Dimension", "dashboard_metrics", "market_breakdown", "market_meta"]
