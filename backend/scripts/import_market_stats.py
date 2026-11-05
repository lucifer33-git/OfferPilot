"""把岗位市场聚合数据导入 `job_market_stats`（幂等，按 stat_date 覆盖）。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts\\import_market_stats.py
    .venv\\Scripts\\python.exe scripts\\import_market_stats.py ^
        --file data/jobs/aggregates/job_market_stats.json

口径说明：
- 只读 `backend/data/jobs/aggregates/job_market_stats.json`，不重新采集、不改数据内容；
- 落库粒度取 `metrics.primary_city`（岗位主城市），各城市计数之和等于样本总量 1245，
  因此 `sample_size` / `job_count` 的合计与数据集一致；
- 数据集没有行业维度，也没有「城市 × 学历」交叉表，所以 `industry_code` /
  `education_required` 统一写空串（= 全国/不限），不臆造维度；
- 技能频次是全局口径，写进每行 `top_skills`，仅用于看板的全局技能计数，不按城市拆分；
- 数据集不含薪资，`avg_salary_*` / `median_salary` 写 NULL，接口会返回 `average_salary=null`；
- 同日重复执行会先删除该 `stat_date` 的旧行再写入，其他日期快照保持不变。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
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
DEFAULT_FILE = BACKEND_ROOT / "data" / "jobs" / "aggregates" / "job_market_stats.json"


def load_payload(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def parse_timestamp(raw: str) -> datetime:
    """带偏移 ISO 字符串 → UTC naive（项目统一存储口径）。"""
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        raise ValueError("data_as_of 缺少时区偏移，拒绝导入")
    return value.astimezone(UTC).replace(tzinfo=None)


def build_rows(payload: dict[str, Any]) -> tuple[date, list[dict[str, Any]]]:
    """按主城市拆分样本，返回 (stat_date, 行数据)；计数不自洽时拒绝导入。"""
    as_of = parse_timestamp(payload["data_as_of"])
    stat_date = as_of.astimezone(CST).date()
    total = int(payload["overview"]["total_active_samples"])
    city_metric = payload["metrics"]["primary_city"]
    buckets = city_metric["buckets"]

    bucket_total = sum(int(bucket["count"]) for bucket in buckets)
    if bucket_total != total or int(city_metric["sample_size"]) != total:
        raise ValueError(
            f"聚合数据计数不自洽：城市合计 {bucket_total}、样本 {total}、"
            f"metric.sample_size {city_metric['sample_size']}"
        )

    sources = ",".join(payload.get("sources", {}).keys()) or "dataset"
    skills = [
        {"name": str(bucket["key"]), "count": int(bucket["count"])}
        for bucket in payload["metrics"]["skills"]["buckets"]
    ]

    rows = [
        {
            "stat_date": stat_date,
            "city": str(bucket["key"]),
            "industry_code": "",
            "education_required": "",
            "job_count": int(bucket["count"]),
            "sample_size": int(bucket["count"]),
            "avg_salary_min": None,
            "avg_salary_max": None,
            "median_salary": None,
            "top_skills": skills,
            "source": sources,
            "collected_at": as_of,
        }
        for bucket in buckets
    ]
    return stat_date, rows


async def import_payload(session: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    """覆盖同 stat_date 的旧数据后写入新行（幂等）。"""
    stat_date, rows = build_rows(payload)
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
    return {
        "stat_date": stat_date.isoformat(),
        "deleted": deleted,
        "inserted": len(rows),
        "rows_after_commit": int(remaining or 0),
        "sample_size": sum(row["sample_size"] for row in rows),
        "source": rows[0]["source"] if rows else "",
        "collected_at": rows[0]["collected_at"].isoformat() if rows else None,
    }


async def run(path: Path) -> dict[str, Any]:
    payload = load_payload(path)
    async with SessionLocal() as session:
        return await import_payload(session, payload)


def main() -> int:
    parser = argparse.ArgumentParser(description="导入岗位市场聚合数据到 job_market_stats")
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help="聚合 JSON 路径，默认 data/jobs/aggregates/job_market_stats.json",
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
