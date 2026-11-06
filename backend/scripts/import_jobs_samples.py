"""把 `data/jobs/normalized/jobs_samples.csv` 导入 `jobs` / `companies` 及技能、专业关系表。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts\\import_jobs_samples.py

口径：
- 幂等：岗位主键由数据源 id（`source_id:source_job_id`）或
  `company|title|primary_city|publish_date` 的 SHA-256 派生，重复执行只更新不新增；
- 薪资列在 CSV 中不存在，`salary_min` / `salary_max` 写 NULL（不填 0）；
- 描述 / 要求原文不在 CSV 中，`description` / `requirements` 写空串；
- 腾讯来源 888 条缺少 `publish_date`，`published_at` 回退为 `collected_at`；
- 技能 / 专业按名称落字典表，再写 job_skills / job_majors 关系；
- 行业字段无数据，`industry_code` 留空；`headcount` 默认 1。
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import sys
import uuid
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import delete, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import Company, DimMajor, DimSkill, Job, JobMajor, JobSkill  # noqa: E402

CST = timezone(timedelta(hours=8))
DEFAULT_FILE = BACKEND_ROOT / "data" / "jobs" / "normalized" / "jobs_samples.csv"
NAMESPACE = uuid.UUID("6f1c2d0e-6b4a-5f7c-9d8e-2a3b4c5d6e7f")

EDUCATION_MAP = (
    ("博士", "DOCTOR"),
    ("硕士", "MASTER"),
    ("本科", "BACHELOR"),
    ("大专", "ASSOCIATE"),
    ("专科", "ASSOCIATE"),
)


def _uuid_for(key: str) -> str:
    return str(uuid.uuid5(NAMESPACE, key))


def _dedup_hash(row: dict[str, str]) -> str:
    source_job_id = row["source_job_id"].strip()
    if source_job_id:
        raw = f"{row['source_id'].strip()}:{source_job_id}"
    else:
        raw = "|".join(
            (
                row["company"].strip(),
                row["title"].strip(),
                row["primary_city"].strip(),
                row["publish_date"].strip(),
            )
        )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _dim_code(prefix: str, name: str) -> str:
    return f"{prefix}{hashlib.sha1(name.encode('utf-8')).hexdigest()[:10].upper()}"


def _parse_ts(raw: str) -> datetime:
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        raise ValueError(f"时间缺少时区偏移：{raw}")
    return value.astimezone(UTC).replace(tzinfo=None)


def _published_at(row: dict[str, str]) -> datetime:
    publish_date = row["publish_date"].strip()
    if publish_date:
        return datetime.fromisoformat(publish_date).replace(tzinfo=CST).astimezone(UTC).replace(
            tzinfo=None
        )
    return _parse_ts(row["collected_at"])


def _education(raw: str) -> str:
    value = raw.strip()
    for marker, code in EDUCATION_MAP:
        if marker in value:
            return code
    return "UNLIMITED"


def _split(raw: str) -> list[str]:
    return [item.strip() for item in raw.split("|") if item.strip()]


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


async def import_rows(session: AsyncSession, rows: list[dict[str, str]]) -> dict[str, Any]:
    existing_companies = {
        company.name: company for company in (await session.scalars(select(Company))).all()
    }
    existing_skills = {
        skill.name: skill for skill in (await session.scalars(select(DimSkill))).all()
    }
    existing_majors = {
        major.name: major for major in (await session.scalars(select(DimMajor))).all()
    }
    skills_by_code = {skill.code for skill in existing_skills.values()}
    majors_by_code = {major.code for major in existing_majors.values()}

    job_ids = [_uuid_for(_dedup_hash(row)) for row in rows]
    existing_jobs = {
        job.id: job for job in (await session.scalars(select(Job).where(Job.id.in_(job_ids)))).all()
    }

    companies_added = 0
    jobs_added = 0
    jobs_updated = 0
    skills_added = 0
    majors_added = 0

    for row, job_id in zip(rows, job_ids, strict=True):
        company_name = row["company"].strip() or "未知企业"
        company = existing_companies.get(company_name)
        if company is None:
            company = Company(id=_uuid_for(f"company:{company_name}"), name=company_name)
            session.add(company)
            existing_companies[company_name] = company
            companies_added += 1

        skill_codes: list[str] = []
        for name in _split(row["skills"]):
            dim = existing_skills.get(name)
            if dim is None:
                code = _dim_code("SK", name)
                if code in skills_by_code:
                    code = _dim_code("SKX", name)
                dim = DimSkill(code=code, name=name)
                session.add(dim)
                existing_skills[name] = dim
                skills_by_code.add(code)
                skills_added += 1
            skill_codes.append(dim.code)

        major_codes: list[str] = []
        for name in _split(row["majors"]):
            dim = existing_majors.get(name)
            if dim is None:
                code = _dim_code("MJ", name)
                if code in majors_by_code:
                    code = _dim_code("MJX", name)
                dim = DimMajor(code=code, name=name)
                session.add(dim)
                existing_majors[name] = dim
                majors_by_code.add(code)
                majors_added += 1
            major_codes.append(dim.code)

        job = existing_jobs.get(job_id)
        if job is None:
            job = Job(id=job_id, dedup_hash=_dedup_hash(row))
            session.add(job)
            existing_jobs[job_id] = job
            jobs_added += 1
        else:
            jobs_updated += 1

        job.company_id = company.id
        job.company_name = company_name
        job.title = row["title"].strip() or "未命名岗位"
        job.industry_code = None
        job.city = row["primary_city"].strip() or "不限"
        # CSV 没有薪资列：保持 NULL，不填 0
        job.salary_min = None
        job.salary_max = None
        job.education_required = _education(row["education_required"])
        job.headcount = 1
        job.hired_count = 0
        job.applicants_30d = 0
        job.description = ""
        job.requirements = ""
        job.source = row["source_id"].strip() or "dataset"
        job.status = "PUBLISHED" if row["is_active"].strip() == "1" else "OFFLINE"
        job.published_at = _published_at(row)

        # 关系表覆盖式写入，重复执行不累加
        await session.execute(delete(JobSkill).where(JobSkill.job_id == job_id))
        await session.execute(delete(JobMajor).where(JobMajor.job_id == job_id))
        for code in skill_codes:
            session.add(JobSkill(job_id=job_id, skill_code=code))
        for code in major_codes:
            session.add(JobMajor(job_id=job_id, major_code=code))

    await session.commit()
    return {
        "rows": len(rows),
        "companies_added": companies_added,
        "jobs_added": jobs_added,
        "jobs_updated": jobs_updated,
        "skills_added": skills_added,
        "majors_added": majors_added,
    }


async def run(path: Path) -> dict[str, Any]:
    rows = load_rows(path)
    async with SessionLocal() as session:
        return await import_rows(session, rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="导入岗位样本到 jobs / companies")
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help="样本 CSV 路径，默认 data/jobs/normalized/jobs_samples.csv",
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
