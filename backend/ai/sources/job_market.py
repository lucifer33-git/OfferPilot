"""岗位市场数据抽象层：只暴露“岗位统计 + 技能要求”，不出现任何表名。

生产适配器由 app 层实现（查询现有 jobs/job_skills 等表），
ai 层只依赖下方 Protocol 与 InMemory 实现，保证可替换、可测试。
"""

from __future__ import annotations

from typing import Protocol

from pydantic import Field

from ..schemas import SkillDemand, StrictModel


class JobMarketStats(StrictModel):
    job_title: str = Field(min_length=1, max_length=64)
    city: str | None = Field(default=None, max_length=32)
    sample_size: int = Field(default=0, ge=0)
    salary_min: int | None = Field(default=None, ge=0)
    salary_p50: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    top_skills: list[SkillDemand] = Field(default_factory=list, max_length=10)
    education_distribution: dict[str, int] = Field(default_factory=dict)
    # 数据覆盖率 0–1，低覆盖时输出必须标记置信度不足
    source_coverage: float = Field(default=0.0, ge=0.0, le=1.0)
    updated_at: str | None = Field(default=None, max_length=32)


class JobRequirement(StrictModel):
    ref: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=64)
    company_name: str | None = Field(default=None, max_length=64)
    city: str | None = Field(default=None, max_length=32)
    education_required: str | None = Field(default=None, max_length=16)
    required_skills: list[SkillDemand] = Field(default_factory=list, max_length=10)
    snippet: str | None = Field(default=None, max_length=600)


class JobMarketSource(Protocol):
    async def stats(self, *, job_title: str, city: str | None = None) -> JobMarketStats: ...

    async def requirements(
        self, *, job_title: str, city: str | None = None, limit: int = 3
    ) -> list[JobRequirement]: ...


def _matches(target: str, candidate: str) -> bool:
    left = target.strip().casefold()
    right = candidate.strip().casefold()
    return bool(left) and bool(right) and (left in right or right in left)


class InMemoryJobMarketSource:
    """测试、演示与比赛现场使用；数据由调用方注入。"""

    def __init__(
        self,
        stats: list[JobMarketStats] | None = None,
        requirements: list[JobRequirement] | None = None,
    ) -> None:
        self._stats = stats or []
        self._requirements = requirements or []

    async def stats(self, *, job_title: str, city: str | None = None) -> JobMarketStats:
        for item in self._stats:
            city_ok = not city or not item.city or city in item.city
            if _matches(job_title, item.job_title) and city_ok:
                return item
        return JobMarketStats(
            job_title=job_title, city=city, sample_size=0, source_coverage=0.0
        )

    async def requirements(
        self, *, job_title: str, city: str | None = None, limit: int = 3
    ) -> list[JobRequirement]:
        matched = [
            item
            for item in self._requirements
            if _matches(job_title, item.title) and (not city or not item.city or city in item.city)
        ]
        return matched[: max(0, limit)]


__all__ = ["InMemoryJobMarketSource", "JobMarketSource", "JobMarketStats", "JobRequirement"]
