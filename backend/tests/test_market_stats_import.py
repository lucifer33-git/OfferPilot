"""聚合数据导入测试：多维口径映射、按 stat_date 覆盖、真实数据集自洽性。"""

from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import func, select

from app.models import JobMarketStat
from scripts.import_market_stats import DEFAULT_FILE, build_rows, import_rows

HEADER = [
    "sample_id",
    "source_id",
    "source_name",
    "company",
    "source_job_id",
    "title",
    "job_family",
    "recruitment_type",
    "audience",
    "primary_city",
    "education_required",
    "majors",
    "skills",
    "publish_date",
    "collected_at",
    "is_active",
]

BASE_ROWS = [
    {
        "sample_id": "s1",
        "source_id": "jd_campus",
        "source_name": "京东校园招聘官网",
        "company": "京东",
        "source_job_id": "1",
        "title": "后端开发",
        "job_family": "技术研发",
        "recruitment_type": "internship",
        "audience": "在校生（实习）",
        "primary_city": "上海",
        "education_required": "本科及以上",
        "majors": "计算机|软件工程",
        "skills": "Python|SQL",
        "publish_date": "2026-07-01",
        "collected_at": "2026-11-04T17:23:35+08:00",
        "is_active": "1",
    },
    {
        "sample_id": "s2",
        "source_id": "tencent_campus",
        "source_name": "腾讯校园招聘",
        "company": "腾讯",
        "source_job_id": "2",
        "title": "算法工程师",
        "job_family": "技术研发",
        "recruitment_type": "campus_fulltime",
        "audience": "应届毕业生",
        "primary_city": "上海",
        "education_required": "硕士及以上",
        "majors": "",
        "skills": "Python",
        "publish_date": "2026-08-01",
        "collected_at": "2026-11-04T17:23:35+08:00",
        "is_active": "1",
    },
    {
        "sample_id": "s3",
        "source_id": "tencent_campus",
        "source_name": "腾讯校园招聘",
        "company": "腾讯",
        "source_job_id": "3",
        "title": "产品运营",
        "job_family": "产品",
        "recruitment_type": "campus_fulltime",
        "audience": "应届毕业生",
        "primary_city": "北京",
        "education_required": "不限",
        "majors": "金融",
        "skills": "SQL",
        "publish_date": "2026-08-02",
        "collected_at": "2026-11-04T17:23:35+08:00",
        "is_active": "1",
    },
    {
        "sample_id": "s4",
        "source_id": "jd_campus",
        "source_name": "京东校园招聘官网",
        "company": "京东",
        "source_job_id": "4",
        "title": "下线岗位",
        "job_family": "技术研发",
        "recruitment_type": "internship",
        "audience": "在校生（实习）",
        "primary_city": "上海",
        "education_required": "本科及以上",
        "majors": "",
        "skills": "Python",
        "publish_date": "2026-01-01",
        "collected_at": "2026-11-04T17:23:35+08:00",
        "is_active": "0",
    },
]


def write_csv(path: Path, rows: list[dict[str, str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _by_dimension(rows: list[dict], dimension: str) -> dict[str, dict]:
    return {
        row["dimension_value"]: row for row in rows if row["dimension"] == dimension
    }


def test_build_rows_maps_all_dimensions(tmp_path):
    path = write_csv(tmp_path / "samples.csv", BASE_ROWS)
    stat_date, rows = build_rows(path)

    assert stat_date == date(2026, 11, 4)
    cities = _by_dimension(rows, "CITY")
    assert {key: row["job_count"] for key, row in cities.items()} == {"上海": 2, "北京": 1}
    assert cities["上海"]["city"] == "上海"

    assert _by_dimension(rows, "JOB_TYPE")["技术研发"]["job_count"] == 2
    identities = _by_dimension(rows, "IDENTITY")
    assert {key: row["job_count"] for key, row in identities.items()} == {
        "实习": 1,
        "应届": 2,
        "社招": 0,
    }

    education = _by_dimension(rows, "EDUCATION")
    assert {key: row["job_count"] for key, row in education.items()} == {
        "本科及以上": 1,
        "硕士及以上": 1,
        "不限": 1,
    }

    majors = _by_dimension(rows, "MAJOR")
    assert {key: row["job_count"] for key, row in majors.items()} == {
        "计算机": 1,
        "软件工程": 1,
        "不限": 1,
        "金融": 1,
    }

    skills = _by_dimension(rows, "SKILL")
    assert {key: row["job_count"] for key, row in skills.items()} == {"Python": 2, "SQL": 2}
    assert all(row["avg_salary_min"] is None for row in rows)
    assert all(row["avg_salary_max"] is None for row in rows)
    assert rows[0]["source"] == "jd_campus,tencent_campus"
    assert rows[0]["collected_at"] == datetime(2026, 11, 4, 9, 23, 35)


async def test_import_is_idempotent_for_same_stat_date(session_factory, tmp_path):
    path = write_csv(tmp_path / "samples.csv", BASE_ROWS)
    _, rows = build_rows(path)

    async with session_factory() as session:
        first = await import_rows(session, rows)
    async with session_factory() as session:
        second = await import_rows(session, rows)
        count = await session.scalar(
            select(func.count())
            .select_from(JobMarketStat)
            .where(JobMarketStat.stat_date == date(2026, 11, 4))
        )

    assert first["inserted"] == second["inserted"] == len(rows)
    assert second["deleted"] == len(rows)
    assert count == len(rows)


async def test_import_overwrites_changed_dimension(session_factory, tmp_path):
    path = write_csv(tmp_path / "samples.csv", BASE_ROWS)
    _, rows = build_rows(path)
    async with session_factory() as session:
        await import_rows(session, rows)

    changed = [dict(row) for row in BASE_ROWS[:2]]
    changed[0]["primary_city"] = "深圳"
    changed[1]["primary_city"] = "深圳"
    _, new_rows = build_rows(write_csv(tmp_path / "changed.csv", changed))

    async with session_factory() as session:
        await import_rows(session, new_rows)
        cities = (
            await session.scalars(
                select(JobMarketStat)
                .where(JobMarketStat.stat_date == date(2026, 11, 4))
                .where(JobMarketStat.dimension == "CITY")
            )
        ).all()

    assert {row.dimension_value for row in cities} == {"深圳"}
    assert sum(row.job_count for row in cities) == 2


def test_real_dataset_counts_are_consistent():
    stat_date, rows = build_rows(DEFAULT_FILE)

    assert stat_date == date(2026, 11, 4)
    for dimension in ("CITY", "JOB_TYPE", "IDENTITY", "EDUCATION"):
        assert sum(
            row["job_count"] for row in rows if row["dimension"] == dimension
        ) == 1245
    assert len([row for row in rows if row["dimension"] == "SKILL"]) <= 30
    # 数据集只有校招，社招真实计数为 0
    social = _by_dimension(rows, "IDENTITY")["社招"]
    assert social["job_count"] == 0
