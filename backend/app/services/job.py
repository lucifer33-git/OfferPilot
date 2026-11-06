"""岗位与看板服务：列表筛选、详情、公司信息、推荐与首页指标。

性能口径（MVP）：
- 列表筛选走 `EXISTS` 子查询，避免 n─n JOIN 造成重复行；
- 关键词先用 `LIKE`（SQLite 无 FTS 时可用），迁移 MySQL/PG 时替换为全文索引（TODO）；
- 推荐与看板指标在应用层计算，岗位量上来后改为离线事实表 / 缓存（TODO）。
"""

from __future__ import annotations

from sqlalchemy import (
    exists,
    func,
    or_,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import (
    Company,
    DimIndustry,
    DimMajor,
    DimSkill,
    Job,
    JobMajor,
    JobSkill,
    User,
    UserSkill,
)
from app.services import market as market_service
from app.services.profile import serialize_profile
from app.utils.context import iso_now

SORTABLE = {
    "published_at": (Job.published_at, "desc"),
    "-published_at": (Job.published_at, "desc"),
    "salary_max": (Job.salary_max, "asc"),
    "-salary_max": (Job.salary_max, "desc"),
    "gap_count": ((Job.headcount - Job.hired_count), "desc"),
    "competition_index": (Job.applicants_30d / func.nullif(Job.headcount, 0), "desc"),
}


def _split_csv(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _gap_count(job: Job) -> int:
    return max(job.headcount - job.hired_count, 0)


def _competition_index(job: Job) -> float:
    if job.headcount <= 0:
        return 0.0
    return round(job.applicants_30d / job.headcount, 2)


def _empty_page(page: int, page_size: int) -> dict:
    return {"items": [], "page": page, "page_size": page_size, "total": 0, "has_next": False}


async def resolve_skill_codes(db: AsyncSession, values: list[str]) -> list[str]:
    """筛选参数既接受字典 code，也接受技能名；解析不到就返回空（结果为空）。"""
    if not values:
        return []
    codes = {value for value in values if value.isupper() and len(value) <= 32}
    names = [value for value in values if value not in codes]
    if names:
        rows = await db.execute(
            select(DimSkill.code, DimSkill.name).where(
                or_(DimSkill.code.in_(names), DimSkill.name.in_(names))
            )
        )
        for code, name in rows:
            if name in names:
                codes.add(code)
    return sorted(codes)


async def resolve_major_code(db: AsyncSession, value: str | None) -> str | None:
    if not value:
        return None
    row = await db.scalar(
        select(DimMajor.code).where(or_(DimMajor.code == value, DimMajor.name == value))
    )
    return row


async def list_jobs(
    db: AsyncSession,
    *,
    page: int,
    page_size: int,
    q: str | None = None,
    industry_code: str | None = None,
    city: str | None = None,
    education_required: str | None = None,
    salary_min: int | None = None,
    salary_max: int | None = None,
    major: str | None = None,
    skills: list[str] | None = None,
    gap_only: bool = False,
    sort: str = "-published_at",
) -> dict:
    if salary_min is not None and salary_max is not None and salary_min > salary_max:
        raise ApiError(40002, "salary_min 不能大于 salary_max")
    if sort not in SORTABLE:
        raise ApiError(40002, "不支持的排序字段")

    conditions = [Job.status == "PUBLISHED"]

    industries = _split_csv(industry_code)
    if industries:
        conditions.append(Job.industry_code.in_(industries))
    cities = _split_csv(city)
    if cities:
        conditions.append(Job.city.in_(cities))
    if education_required:
        conditions.append(Job.education_required == education_required)
    if salary_min is not None:
        conditions.append(Job.salary_max >= salary_min)
    if salary_max is not None:
        conditions.append(Job.salary_min <= salary_max)
    if gap_only:
        conditions.append(Job.headcount > Job.hired_count)
    if q:
        pattern = f"%{q}%"
        skill_match = exists(
            select(JobSkill.job_id)
            .join(DimSkill, DimSkill.code == JobSkill.skill_code)
            .where(JobSkill.job_id == Job.id, DimSkill.name.ilike(pattern))
        )
        conditions.append(
            or_(Job.title.ilike(pattern), Job.company_name.ilike(pattern), skill_match)
        )

    if skills:
        codes = await resolve_skill_codes(db, skills)
        if not codes:
            return _empty_page(page, page_size)
        conditions.append(
            exists(
                select(JobSkill.job_id).where(
                    JobSkill.job_id == Job.id, JobSkill.skill_code.in_(codes)
                )
            )
        )

    if major:
        code = await resolve_major_code(db, major)
        if code is None:
            return _empty_page(page, page_size)
        conditions.append(
            exists(
                select(JobMajor.job_id).where(
                    JobMajor.job_id == Job.id, JobMajor.major_code == code
                )
            )
        )

    total = (
        await db.scalar(select(func.count()).select_from(Job).where(*conditions))
    ) or 0

    order_column, direction = SORTABLE[sort]
    ordering = order_column.desc() if direction == "desc" else order_column.asc()
    jobs = (
        await db.scalars(
            select(Job)
            .where(*conditions)
            .order_by(ordering, Job.published_at.desc(), Job.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return {
        "items": await serialize_jobs(db, list(jobs)),
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
        "market_meta": await market_service.market_meta(db, total),
    }


async def serialize_jobs(db: AsyncSession, jobs: list[Job]) -> list[dict]:
    if not jobs:
        return []
    job_ids = [job.id for job in jobs]

    skill_rows = await db.execute(
        select(
            JobSkill.job_id,
            JobSkill.skill_code,
            JobSkill.required_level,
            DimSkill.name,
        )
        .join(DimSkill, DimSkill.code == JobSkill.skill_code)
        .where(JobSkill.job_id.in_(job_ids))
    )
    skills: dict[str, list[dict]] = {}
    for job_id, code, level, name in skill_rows:
        skills.setdefault(job_id, []).append(
            {"code": code, "name": name, "required_level": level}
        )

    major_rows = await db.execute(
        select(JobMajor.job_id, JobMajor.major_code, DimMajor.name)
        .join(DimMajor, DimMajor.code == JobMajor.major_code)
        .where(JobMajor.job_id.in_(job_ids))
    )
    majors: dict[str, list[str]] = {}
    for job_id, _code, name in major_rows:
        majors.setdefault(job_id, []).append(name)

    industry_codes = {job.industry_code for job in jobs if job.industry_code}
    industry_names: dict[str, str] = {}
    if industry_codes:
        rows = await db.execute(
            select(DimIndustry.code, DimIndustry.name).where(
                DimIndustry.code.in_(industry_codes)
            )
        )
        industry_names = {code: name for code, name in rows}

    return [
        {
            "id": job.id,
            "title": job.title,
            "company_id": job.company_id,
            "company_name": job.company_name,
            "industry_code": job.industry_code,
            "industry_name": industry_names.get(job.industry_code or ""),
            "city": job.city,
            "salary_min": job.salary_min,
            "salary_max": job.salary_max,
            "education_required": job.education_required,
            "majors": majors.get(job.id, []),
            "skills": skills.get(job.id, []),
            "headcount": job.headcount,
            "gap_count": _gap_count(job),
            "competition_index": _competition_index(job),
            "source": job.source,
            "description": job.description,
            "requirements": job.requirements,
            "status": job.status,
            "published_at": iso_now(job.published_at),
            "created_at": iso_now(job.created_at),
            "updated_at": iso_now(job.updated_at),
        }
        for job in jobs
    ]


async def get_job(db: AsyncSession, job_id: str) -> dict:
    job = await db.scalar(
        select(Job).where(Job.id == job_id, Job.status == "PUBLISHED")
    )
    if job is None:
        raise ApiError(40001)
    payload = (await serialize_jobs(db, [job]))[0]
    company = await db.scalar(select(Company).where(Company.id == job.company_id))
    if company is not None:
        payload["company"] = await serialize_company(db, company)
    return payload


async def serialize_company(db: AsyncSession, company: Company) -> dict:
    job_count = (
        await db.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.company_id == company.id, Job.status == "PUBLISHED")
        )
    ) or 0
    average_salary = await db.scalar(
        select(func.avg((Job.salary_min + Job.salary_max) / 2.0)).where(
            Job.company_id == company.id, Job.status == "PUBLISHED"
        )
    )
    industry_name = None
    if company.industry_code:
        industry_name = await db.scalar(
            select(DimIndustry.name).where(DimIndustry.code == company.industry_code)
        )
    return {
        "id": company.id,
        "name": company.name,
        "industry_code": company.industry_code,
        "industry_name": industry_name,
        "scale": company.scale,
        "city": company.city,
        "is_target": company.is_target,
        "description": company.description,
        "published_job_count": job_count,
        "average_salary": round(average_salary) if average_salary else None,
    }


async def get_company(db: AsyncSession, company_id: str) -> dict:
    company = await db.scalar(select(Company).where(Company.id == company_id))
    if company is None:
        raise ApiError(10002, "企业不存在")
    return await serialize_company(db, company)


async def _published_jobs(db: AsyncSession, limit: int) -> list[Job]:
    return list(
        (
            await db.scalars(
                select(Job)
                .where(Job.status == "PUBLISHED")
                .order_by(Job.published_at.desc(), Job.id)
                .limit(limit)
            )
        ).all()
    )


async def _user_skill_keys(db: AsyncSession, user_id: str) -> tuple[set[str], set[str]]:
    rows = (
        await db.scalars(select(UserSkill).where(UserSkill.user_id == user_id))
    ).all()
    codes = {row.skill_code for row in rows if row.skill_code}
    names = {row.skill_name for row in rows}
    return codes, names


def _match_ratio(job_skills: list[dict], codes: set[str], names: set[str]) -> tuple[int, int]:
    matched = 0
    for skill in job_skills:
        if skill["code"] in codes or skill["name"] in names:
            matched += 1
    return matched, len(job_skills)


async def recommended_jobs(
    db: AsyncSession, user: User | None, limit: int
) -> tuple[list[dict], dict[str, str]]:
    """登录用户按技能命中率排序；访客返回最新岗位。"""
    if user is None:
        return await serialize_jobs(db, await _published_jobs(db, limit)), {}

    codes, names = await _user_skill_keys(db, user.id)
    candidates = await _published_jobs(db, 60)
    if not codes and not names:
        return await serialize_jobs(db, candidates[:limit]), {}

    serialized = await serialize_jobs(db, candidates)
    by_id = {item["id"]: item for item in serialized}
    scored: list[tuple[float, Job, int, int]] = []
    for job in candidates:
        matched, total = _match_ratio(by_id[job.id]["skills"], codes, names)
        if total == 0:
            continue
        scored.append((matched / total, job, matched, total))
    scored.sort(key=lambda row: (-row[0], -row[1].published_at.timestamp(), row[1].id))

    reasons: dict[str, str] = {}
    items: list[dict] = []
    for _ratio, job, matched, total in scored[:limit]:
        items.append(by_id[job.id])
        reasons[job.id] = f"技能命中 {matched}/{total}"
    if not items:
        items = await serialize_jobs(db, candidates[:limit])
    return items, reasons


async def dashboard_summary(db: AsyncSession, user: User | None) -> dict:
    market_metrics, market_meta = await market_service.dashboard_metrics(db)
    breakdowns = await market_service.dashboard_breakdowns(db, limit=10)
    company_count = (
        await db.scalar(select(func.count()).select_from(Company))
    ) or 0
    skill_count = (await db.scalar(select(func.count()).select_from(DimSkill))) or 0
    gap_rows = await db.execute(
        select(Job.headcount, Job.hired_count).where(Job.status == "PUBLISHED")
    )
    total_gap = sum(max(head - hired, 0) for head, hired in gap_rows)

    payload: dict = {
        "metrics": {
            "published_jobs": market_metrics["published_jobs"],
            "companies": company_count,
            "cities": market_metrics["cities"],
            "industries": market_metrics.get("industries"),
            "skills": skill_count or market_metrics.get("skills"),
            "average_salary": market_metrics["average_salary"],
            "total_gap": total_gap,
            "sample_size": market_metrics["sample_size"],
        },
        "market_meta": market_meta,
        "breakdowns": breakdowns,
        "recommended_jobs": [],
        "recommend_reasons": {},
    }
    if user is not None:
        profile = await serialize_profile(db, user)
        payload["profile"] = {
            "profile_completeness": profile["profile_completeness"],
            "skill_count": len(profile["skills"]),
            "city": profile["city"],
            "target_job_titles": profile["target_job_titles"],
        }

    items, reasons = await recommended_jobs(db, user, settings.dashboard_recommend_limit)
    payload["recommended_jobs"] = items
    payload["recommend_reasons"] = reasons
    return payload
