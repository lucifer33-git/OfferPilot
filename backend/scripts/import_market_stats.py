"""把岗位样本（CSV）聚合为多维市场统计并导入 `job_market_stats`（幂等）。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts\\import_market_stats.py
    .venv\\Scripts\\python.exe scripts\\import_market_stats.py ^
        --file data/jobs/normalized/jobs_samples.csv

口径说明：
- 只读 `backend/data/jobs/normalized/jobs_samples.csv`（`is_active=1` 的在招岗位），
  不重新采集、不改数据内容；
- 落库粒度改为「维度 + 维度取值」，同一 `stat_date` 一次性写入：
  `CITY`（primary_city）、`JOB_TYPE`（job_family）、`IDENTITY`（实习/应届/社招）、
  `EDUCATION`（原始学历要求）、`MAJOR`（专业要求，多值）、`SKILL`（技能要求 Top N）；
- `job_count` / `sample_size` 均为该分组内岗位数；**不同维度之间不可相加**，
  城市维度各行之和等于样本总量 1245；
- 专业 / 技能为一岗多值统计，占比按「命中岗位数 / 样本总量」计算，总和可能超过 100%；
- 技能只保留 Top 30（按命中次数），完整技能集合仍可通过 `jobs` 表关联查询；
- CSV 无薪资字段，`avg_salary_*` / `median_salary` 写 NULL，接口返回 `average_salary=null`；
- 数据集只有校招（实习 + 应届），`IDENTITY` 中「社招」真实计数为 0，仍显式写入 0；
- 同日重复执行会先删除该 `stat_date` 的全部旧行再写入，其他日期快照保持不变。
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
from collections import Counter
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import delete, func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import JobMarketStat  # noqa: E402

CST = timezone(timedelta(hours=8))
DEFAULT_FILE = BACKEND_ROOT / "data" / "jobs" / "normalized" / "jobs_samples.csv"
SKILL_TOP_N = 30

CITY = "CITY"
JOB_TYPE = "JOB_TYPE"
IDENTITY = "IDENTITY"
EDUCATION = "EDUCATION"
MAJOR = "MAJOR"
SKILL = "SKILL"
IDENTITY_VALUES = ("实习", "应届", "社招")


def parse_timestamp(raw: str) -> datetime:
    """带偏移 ISO 字符串 → UTC naive（项目统一存储口径）。"""
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        raise ValueError("collected_at 缺少时区偏移，拒绝导入")
    return value.astimezone(UTC).replace(tzinfo=None)


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = [
            row
            for row in csv.DictReader(handle)
            if (row.get("is_active") or "").strip() == "1"
        ]
    if not rows:
        raise ValueError(f"没有在招岗位样本：{path}")
    return rows


def _split(value: str | None, fallback: str = "不限") -> list[str]:
    parts = [part.strip() for part in (value or "").split("|") if part.strip()]
    return sorted(set(parts)) or [fallback]


def _identity(row: dict[str, str]) -> str:
    audience = row.get("audience") or ""
    if "实习" in audience or row.get("recruitment_type") == "internship":
        return "实习"
    if "应届" in audience or (row.get("recruitment_type") or "").startswith("campus"):
        return "应届"
    return "社招"


def _stat_row(
    stat_date: date,
    dimension: str,
    value: str,
    count: int,
    source: str,
    collected_at: datetime,
) -> dict[str, Any]:
    return {
        "stat_date": stat_date,
        "dimension": dimension,
        "dimension_value": value,
        "city": value if dimension == CITY else "",
        "industry_code": "",
        "education_required": "",
        "job_count": count,
        "sample_size": count,
        "avg_salary_min": None,
        "avg_salary_max": None,
        "median_salary": None,
        "top_skills": [],
        "source": source,
        "collected_at": collected_at,
    }


def build_rows(samples_path: Path) -> tuple[date, list[dict[str, Any]]]:
    """按维度拆分样本，返回 (stat_date, 行数据)；城市合计不自洽时拒绝导入。"""
    samples = load_rows(samples_path)
    total = len(samples)
    collected_at = max(parse_timestamp(row["collected_at"]) for row in samples)
    stat_date = collected_at.astimezone(CST).date()
    sources = ",".join(
        sorted(
            {
                (row.get("source_id") or row.get("source_name") or "").strip()
                for row in samples
            }
            - {""}
        )
    ) or "dataset"

    cities = Counter((row.get("primary_city") or "").strip() or "不限" for row in samples)
    if sum(cities.values()) != total:
        raise ValueError("城市维度计数与样本总量不一致，拒绝导入")

    job_types = Counter((row.get("job_family") or "").strip() or "不限" for row in samples)
    identities = Counter(_identity(row) for row in samples)
    educations = Counter(
        (row.get("education_required") or "").strip() or "未提及" for row in samples
    )
    majors: Counter[str] = Counter()
    skills: Counter[str] = Counter()
    for row in samples:
        majors.update(_split(row.get("majors")))
        skills.update(_split(row.get("skills")))

    rows: list[dict[str, Any]] = []
    for dimension, counter, zero_values in (
        (CITY, cities, ()),
        (JOB_TYPE, job_types, ()),
        (IDENTITY, identities, IDENTITY_VALUES),
        (EDUCATION, educations, ()),
        (MAJOR, majors, ()),
        (SKILL, skills, ()),
    ):
        for value in zero_values:
            counter.setdefault(value, 0)
        limit = SKILL_TOP_N if dimension == SKILL else None
        for value, count in counter.most_common(limit):
            rows.append(
                _stat_row(stat_date, dimension, value, count, sources, collected_at)
            )
    return stat_date, rows


async def import_rows(session: AsyncSession, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """覆盖同 stat_date 的旧数据后写入新行（幂等）。"""
    if not rows:
        raise ValueError("没有可写入的聚合行")
    stat_date = rows[0]["stat_date"]
    result = await session.execute(
        delete(JobMarketStat).where(JobMarketStat.stat_date == stat_date)
    )
    deleted = result.rowcount or 0
    session.add_all([JobMarketStat(**row) for row in rows])
    await session.commit()

    remaining = await session.scalar(
        select(func.count())
        .select_from(JobMarketStat)
        .where(JobMarketStat.stat_date == stat_date)
    )
    dimensions = Counter(row["dimension"] for row in rows)
    return {
        "stat_date": stat_date.isoformat(),
        "deleted": deleted,
        "inserted": len(rows),
        "rows_after_commit": int(remaining or 0),
        "sample_size": sum(item["job_count"] for item in rows if item["dimension"] == CITY),
        "source": rows[0]["source"],
        "collected_at": rows[0]["collected_at"].isoformat(),
        "dimensions": dict(sorted(dimensions.items())),
    }


async def run(path: Path) -> dict[str, Any]:
    _, rows = build_rows(path)
    async with SessionLocal() as session:
        return await import_rows(session, rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="导入岗位样本多维聚合到 job_market_stats")
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help="岗位样本 CSV 路径，默认 data/jobs/normalized/jobs_samples.csv",
    )
    args = parser.parse_args()
    if not args.file.is_file():
        print(f"文件不存在：{args.file}")
        return 1
    summary = asyncio.run(run(args.file))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
