"""岗位市场数据适配器：把 app 层的 jobs / job_skills 表暴露给 `backend/ai/`。

ai 层只依赖 `JobMarketSource` 协议；本模块负责把真实表结构翻译成
`JobMarketStats` 与 `JobRequirement`，不引入任何编造数字：
- 薪资只从库中真实存在 `salary_min/salary_max` 的岗位计算，缺失保持 `None`；
- 技能需求按岗位命中数计算 `demand_share`，并标注样本量；
- 数据覆盖率 = 命中岗位中有结构化技能关系的占比，低覆盖由 ai 层标记置信度不足。
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.schemas import SkillDemand
from ai.sources.job_market import JobMarketStats, JobRequirement
from app.models import DimSkill, Job, JobSkill
from app.utils.context import iso_now

LEVEL_RANK = {"BEGINNER": 1, "INTERMEDIATE": 2, "ADVANCED": 3}
RANK_LEVEL = {rank: level for level, rank in LEVEL_RANK.items()}


def _median(values: list[int]) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return int(round(ordered[len(ordered) // 2]))


def _conditions(job_title: str, city: str | None) -> list:
    """构造岗位筛选条件；空标题 / 空城市不额外收窄，避免把全量当成命中。"""
    conditions = [Job.status == "PUBLISHED"]
    title = job_title.strip()
    if title:
        conditions.append(Job.title.ilike(f"%{title}%"))
    if city:
        conditions.append(Job.city == city)
    return conditions


class DatabaseJobMarketSource:
    """`JobMarketSource` 的 SQLAlchemy 实现；使用调用方传入的请求级会话。"""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def stats(self, *, job_title: str, city: str | None = None) -> JobMarketStats:
        conditions = _conditions(job_title, city)
        total = (
            await self._db.scalar(
                select(func.count()).select_from(Job).where(*conditions)
            )
        ) or 0

        salary_rows = (
            await self._db.execute(
                select(Job.salary_min, Job.salary_max).where(
                    *conditions, Job.salary_min.is_not(None), Job.salary_max.is_not(None)
                )
            )
        ).all()
        lows = [int(low) for low, _ in salary_rows if low is not None]
        highs = [int(high) for _, high in salary_rows if high is not None]
        mids = [int(round((low + high) / 2)) for low, high in salary_rows]

        updated_at = await self._db.scalar(select(func.max(Job.updated_at)).where(*conditions))

        education_rows = (
            await self._db.execute(
                select(Job.education_required, func.count())
                .where(*conditions)
                .group_by(Job.education_required)
            )
        ).all()
        education_distribution = {
            str(education or "UNLIMITED"): int(count) for education, count in education_rows
        }

        skill_rows = (
            await self._db.execute(
                select(
                    JobSkill.skill_code,
                    DimSkill.name,
                    JobSkill.required_level,
                    func.count(),
                )
                .join(Job, Job.id == JobSkill.job_id)
                .join(DimSkill, DimSkill.code == JobSkill.skill_code)
                .where(*conditions)
                .group_by(
                    JobSkill.skill_code, DimSkill.name, JobSkill.required_level
                )
            )
        ).all()

        # 同一技能可能以不同 required_level 出现：取最高要求，并累计岗位数
        skill_counts: dict[str, dict] = {}
        for code, name, level, count in skill_rows:
            bucket = skill_counts.setdefault(
                code, {"name": name, "count": 0, "rank": 0}
            )
            bucket["count"] += int(count)
            bucket["rank"] = max(bucket["rank"], LEVEL_RANK.get(level, 2))

        top_skills = [
            SkillDemand(
                skill=bucket["name"],
                required_level=RANK_LEVEL.get(bucket["rank"], "INTERMEDIATE"),
                demand_share=min(1.0, bucket["count"] / total) if total else 0.0,
                sample_size=bucket["count"],
            )
            for bucket in sorted(
                skill_counts.values(), key=lambda item: (-item["count"], item["name"])
            )[:10]
        ]

        skill_jobs = (
            await self._db.scalar(
                select(func.count(func.distinct(JobSkill.job_id)))
                .join(Job, Job.id == JobSkill.job_id)
                .where(*conditions)
            )
        ) or 0
        coverage = min(1.0, skill_jobs / total) if total else 0.0

        return JobMarketStats(
            job_title=job_title.strip() or "目标岗位",
            city=city,
            sample_size=total,
            salary_min=min(lows) if lows else None,
            salary_p50=_median(mids),
            salary_max=max(highs) if highs else None,
            top_skills=top_skills,
            education_distribution=education_distribution,
            source_coverage=coverage,
            updated_at=iso_now(updated_at) if updated_at else None,
        )

    async def requirements(
        self, *, job_title: str, city: str | None = None, limit: int = 3
    ) -> list[JobRequirement]:
        conditions = _conditions(job_title, city)
        jobs = list(
            (
                await self._db.scalars(
                    select(Job)
                    .where(*conditions)
                    .order_by(Job.published_at.desc(), Job.id)
                    .limit(max(0, limit))
                )
            ).all()
        )
        if not jobs:
            return []

        job_ids = [job.id for job in jobs]
        skill_rows = (
            await self._db.execute(
                select(JobSkill.job_id, DimSkill.name, JobSkill.required_level)
                .join(DimSkill, DimSkill.code == JobSkill.skill_code)
                .where(JobSkill.job_id.in_(job_ids))
            )
        ).all()
        skills_by_job: dict[str, list[tuple[str, str]]] = {}
        skill_counter: dict[str, int] = {}
        for job_id, name, level in skill_rows:
            skills_by_job.setdefault(job_id, []).append((name, level))
            skill_counter[name] = skill_counter.get(name, 0) + 1

        result: list[JobRequirement] = []
        for job in jobs:
            raw_skills = skills_by_job.get(job.id, [])
            required_skills = [
                SkillDemand(
                    skill=name,
                    required_level=level
                    if level in LEVEL_RANK
                    else "INTERMEDIATE",
                    # 该技能在本次岗位样本中的出现比例，避免所有技能共用同一数值
                    demand_share=round(skill_counter.get(name, 0) / len(jobs), 4),
                    sample_size=len(jobs),
                )
                for name, level in raw_skills[:10]
            ]
            snippet = (job.requirements or job.description or "").strip()
            result.append(
                JobRequirement(
                    ref=job.id,
                    title=job.title,
                    company_name=job.company_name,
                    city=job.city,
                    education_required=job.education_required,
                    required_skills=required_skills,
                    snippet=snippet[:600] or None,
                )
            )
        return result


__all__ = ["DatabaseJobMarketSource"]
