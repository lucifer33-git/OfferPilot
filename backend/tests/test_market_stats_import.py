"""聚合数据导入测试：口径映射、按 stat_date 覆盖、真实数据集自洽性。"""

from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime

from sqlalchemy import func, select

from app.models import JobMarketStat
from scripts.import_market_stats import DEFAULT_FILE, build_rows, import_payload, load_payload

SAMPLE_PAYLOAD = {
    "data_as_of": "2026-11-04T17:23:35+08:00",
    "overview": {"total_active_samples": 1245},
    "sources": {"tencent_campus": {}, "jd_campus": {}},
    "metrics": {
        "primary_city": {
            "sample_size": 1245,
            "buckets": [
                {"key": "上海", "count": 800},
                {"key": "北京", "count": 445},
            ],
        },
        "skills": {
            "buckets": [
                {"key": "Python", "count": 300},
                {"key": "Java", "count": 200},
            ]
        },
    },
}


def test_build_rows_maps_dataset_fields():
    stat_date, rows = build_rows(SAMPLE_PAYLOAD)

    assert stat_date == date(2026, 11, 4)
    assert len(rows) == 2
    assert sum(row["sample_size"] for row in rows) == 1245
    assert {row["city"] for row in rows} == {"上海", "北京"}
    # 数据集没有行业/学历交叉维度，统一写空串，不臆造
    assert all(row["industry_code"] == "" for row in rows)
    assert all(row["education_required"] == "" for row in rows)
    # 无薪资数据 → NULL
    assert all(row["avg_salary_max"] is None for row in rows)
    assert rows[0]["source"] == "tencent_campus,jd_campus"
    assert rows[0]["collected_at"] == datetime(2026, 11, 4, 9, 23, 35)


async def test_import_is_idempotent_for_same_stat_date(session_factory):
    async with session_factory() as session:
        first = await import_payload(session, SAMPLE_PAYLOAD)

    async with session_factory() as session:
        second = await import_payload(session, SAMPLE_PAYLOAD)
        count = await session.scalar(
            select(func.count())
            .select_from(JobMarketStat)
            .where(JobMarketStat.stat_date == date(2026, 11, 4))
        )

    assert first["inserted"] == second["inserted"] == 2
    assert second["deleted"] == 2
    assert count == 2


async def test_import_overwrites_changed_bucket(session_factory):
    async with session_factory() as session:
        await import_payload(session, SAMPLE_PAYLOAD)

    changed = deepcopy(SAMPLE_PAYLOAD)
    changed["metrics"]["primary_city"]["buckets"][0]["count"] = 900
    changed["metrics"]["primary_city"]["buckets"][1]["count"] = 345

    async with session_factory() as session:
        await import_payload(session, changed)
        rows = (
            await session.scalars(
                select(JobMarketStat).where(JobMarketStat.stat_date == date(2026, 11, 4))
            )
        ).all()

    assert {row.city: row.sample_size for row in rows} == {"上海": 900, "北京": 345}


def test_real_dataset_counts_are_consistent():
    payload = load_payload(DEFAULT_FILE)
    stat_date, rows = build_rows(payload)

    assert stat_date == date(2026, 11, 4)
    assert sum(row["sample_size"] for row in rows) == payload["overview"]["total_active_samples"]
    assert rows[0]["source"] == "tencent_campus,jd_campus"
