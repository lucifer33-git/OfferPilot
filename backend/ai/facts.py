"""事实组装：把画像、岗位统计、岗位要求与检索结果整理成“可引用事实”。

关键取舍：
- 技能命中率、缺口优先级、薪资区间由代码计算，模型无权修改；
- 所有不可信文本在生成提示词前清洗（注入句式过滤、PII 掩码、长度截断）；
- 输出引用只能来自这里生成的白名单。
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from .guard import neutralize_untrusted
from .retrieval import RetrievedDoc
from .schemas import (
    Citation,
    ProfileFacts,
    ResourceFacts,
    SalaryInsight,
    SkillDemand,
    SkillGap,
)
from .sources.job_market import JobMarketStats, JobRequirement

LEVEL_RANK = {"BEGINNER": 1, "INTERMEDIATE": 2, "ADVANCED": 3}
RANK_LEVEL = {rank: level for level, rank in LEVEL_RANK.items()}
PRIORITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


@dataclass(frozen=True)
class ComputedGap:
    skill_name: str
    required_level: str
    user_level: str | None
    priority: str


@dataclass
class ReportFacts:
    profile: ProfileFacts
    target_title: str
    city: str | None
    focus: tuple[str, ...]
    stats: JobMarketStats
    requirements: tuple[JobRequirement, ...]
    docs: tuple[RetrievedDoc, ...]
    gaps: tuple[ComputedGap, ...]
    matched: int
    total_demands: int
    match_score: int
    salary: SalaryInsight
    citations: tuple[Citation, ...]
    data_insufficient: bool
    injection_flags: tuple[str, ...] = field(default_factory=tuple)

    def to_prompt(self) -> tuple[dict, tuple[str, ...]]:
        """返回（供提示词使用的事实 JSON, 注入命中标记）。"""

        flags: set[str] = set()

        def clean(value: str | None, limit: int) -> str | None:
            result = neutralize_untrusted(value, max_chars=limit)
            flags.update(result.flags)
            return result.text or None

        title = clean(self.target_title, 80) or ""
        profile_payload = {
            "major": clean(self.profile.major, 64),
            "degree": clean(self.profile.degree, 16),
            "city": clean(self.profile.city, 32),
            "graduation_year": self.profile.graduation_year,
            "completeness": self.profile.completeness,
            "skills": [
                {"name": clean(item.name, 64), "level": item.level}
                for item in self.profile.skills[:30]
            ],
            "project_highlights": [
                clean(item, 200) for item in self.profile.project_highlights[:3]
            ],
            "target_job_titles": [clean(item, 64) for item in self.profile.target_job_titles[:3]],
        }
        market_payload = {
            "job_title": clean(self.stats.job_title, 64),
            "city": clean(self.stats.city, 32),
            "sample_size": self.stats.sample_size,
            "salary_min": self.stats.salary_min,
            "salary_p50": self.stats.salary_p50,
            "salary_max": self.stats.salary_max,
            "source_coverage": self.stats.source_coverage,
            "top_skills": [
                {
                    "skill": clean(item.skill, 64),
                    "required_level": item.required_level,
                    "demand_share": item.demand_share,
                    "sample_size": item.sample_size,
                }
                for item in self.stats.top_skills[:8]
            ],
        }
        requirements_payload = [
            {
                "ref": item.ref,
                "title": clean(item.title, 64),
                "company_name": clean(item.company_name, 64),
                "city": clean(item.city, 32),
                "education_required": item.education_required,
                "snippet": clean(item.snippet, 220),
                "required_skills": [
                    {"skill": clean(skill.skill, 64), "required_level": skill.required_level}
                    for skill in item.required_skills[:6]
                ],
            }
            for item in self.requirements[:3]
        ]
        docs_payload = [
            {
                "ref": item.ref,
                "title": clean(item.title, 120),
                "snippet": clean(item.snippet, 240),
                "score": item.score,
            }
            for item in self.docs[:3]
        ]
        payload = {
            "target_job_title_input": title,
            "profile": profile_payload,
            "market": market_payload,
            "job_requirements": requirements_payload,
            "retrieved_docs": docs_payload,
            "computed": {
                "match_score": self.match_score,
                "matched": self.matched,
                "total_demands": self.total_demands,
                "skill_gaps": [
                    {
                        "skill_name": gap.skill_name,
                        "required_level": gap.required_level,
                        "user_level": gap.user_level,
                        "priority": gap.priority,
                    }
                    for gap in self.gaps
                ],
                "data_insufficient": self.data_insufficient,
            },
            "citations": [citation.model_dump() for citation in self.citations],
            "focus": [clean(item, 16) for item in self.focus],
        }
        return payload, tuple(sorted(flags))


@dataclass
class LearningFacts:
    profile: ProfileFacts
    target_title: str
    weeks: int
    gaps: tuple[SkillGap, ...]
    resources: tuple[ResourceFacts, ...]
    docs: tuple[RetrievedDoc, ...]
    citations: tuple[Citation, ...]
    data_insufficient: bool

    def to_prompt(self) -> tuple[dict, tuple[str, ...]]:
        flags: set[str] = set()

        def clean(value: str | None, limit: int) -> str | None:
            result = neutralize_untrusted(value, max_chars=limit)
            flags.update(result.flags)
            return result.text or None

        payload = {
            "target_job_title_input": clean(self.target_title, 80),
            "weeks": self.weeks,
            "profile": {
                "major": clean(self.profile.major, 64),
                "degree": clean(self.profile.degree, 16),
                "city": clean(self.profile.city, 32),
                "completeness": self.profile.completeness,
                "skills": [
                    {"name": clean(item.name, 64), "level": item.level}
                    for item in self.profile.skills[:20]
                ],
                "project_highlights": [
                    clean(item, 160) for item in self.profile.project_highlights[:2]
                ],
            },
            "skill_gaps": [
                {
                    "skill_name": clean(gap.skill_name, 64),
                    "required_level": gap.required_level,
                    "user_level": gap.user_level,
                    "priority": gap.priority,
                }
                for gap in self.gaps[:6]
            ],
            "resources": [
                {
                    "title": clean(item.title, 120),
                    "resource_type": item.resource_type,
                    "url": clean(item.url, 256),
                    "cost_level": item.cost_level,
                    "skills": [clean(skill, 64) for skill in item.skills[:5]],
                }
                for item in self.resources[:8]
            ],
            "retrieved_docs": [
                {
                    "ref": item.ref,
                    "title": clean(item.title, 120),
                    "snippet": clean(item.snippet, 240),
                }
                for item in self.docs[:3]
            ],
            "citations": [citation.model_dump() for citation in self.citations],
        }
        return payload, tuple(sorted(flags))


def _aggregate_demands(
    stats: JobMarketStats, requirements: Sequence[JobRequirement]
) -> list[SkillDemand]:
    merged: dict[str, SkillDemand] = {}

    def add(item: SkillDemand) -> None:
        key = item.skill.strip().casefold()
        if not key:
            return
        existing = merged.get(key)
        if existing is None:
            merged[key] = item
            return
        if LEVEL_RANK[item.required_level] > LEVEL_RANK[existing.required_level]:
            merged[key] = SkillDemand(
                skill=item.skill,
                required_level=item.required_level,
                demand_share=max(item.demand_share, existing.demand_share),
                sample_size=max(item.sample_size, existing.sample_size),
            )

    for item in stats.top_skills:
        add(item)
    for requirement in requirements:
        for item in requirement.required_skills:
            add(item)
    return list(merged.values())


def _skill_gaps(
    demands: Iterable[SkillDemand], profile: ProfileFacts
) -> tuple[tuple[ComputedGap, ...], int]:
    user_rank: dict[str, int] = {}
    for skill in profile.skills:
        key = skill.name.strip().casefold()
        user_rank[key] = max(user_rank.get(key, 0), LEVEL_RANK[skill.level])

    gaps: list[ComputedGap] = []
    matched = 0
    for demand in demands:
        required = LEVEL_RANK[demand.required_level]
        current = user_rank.get(demand.skill.strip().casefold(), 0)
        if current >= required:
            matched += 1
            continue
        deficit = required - current
        gaps.append(
            ComputedGap(
                skill_name=demand.skill,
                required_level=demand.required_level,
                user_level=RANK_LEVEL.get(current),
                priority="HIGH" if deficit >= 2 else "MEDIUM",
            )
        )
    gaps.sort(
        key=lambda gap: (
            PRIORITY_ORDER.get(gap.priority, 3),
            -LEVEL_RANK.get(gap.required_level, 0),
            gap.skill_name,
        )
    )
    return tuple(gaps), matched


def _build_citations(
    stats: JobMarketStats,
    requirements: Sequence[JobRequirement],
    docs: Sequence[RetrievedDoc],
    include_profile: bool = True,
) -> tuple[Citation, ...]:
    citations: list[Citation] = []
    salary_bits = []
    if stats.salary_p50 is not None:
        salary_bits.append(f"P50 {stats.salary_p50} 元/月")
    if stats.salary_min is not None and stats.salary_max is not None:
        salary_bits.append(f"区间 {stats.salary_min}–{stats.salary_max} 元/月")
    market_snippet = (
        f"{stats.job_title}（{stats.city or '全国'}）样本 {stats.sample_size} 条，"
        + ("，".join(salary_bits) if salary_bits else "暂无薪资样本")
    )
    citations.append(
        Citation(
            source="job_market",
            ref="market:stats",
            snippet=neutralize_untrusted(market_snippet, max_chars=300).text,
        )
    )
    for requirement in requirements[:2]:
        snippet_parts = [requirement.title]
        if requirement.company_name:
            snippet_parts.append(requirement.company_name)
        snippet = " · ".join(snippet_parts)
        if requirement.snippet:
            snippet = f"{snippet}：{requirement.snippet}"
        citations.append(
            Citation(
                source="job_posting",
                ref=f"posting:{requirement.ref}",
                snippet=neutralize_untrusted(snippet, max_chars=300).text,
            )
        )
    for doc in docs[:2]:
        citations.append(
            Citation(
                source="retrieval",
                ref=f"retrieval:{doc.ref}",
                snippet=neutralize_untrusted(doc.snippet, max_chars=300).text,
            )
        )
    if include_profile:
        citations.append(Citation(source="profile", ref="profile:skills", snippet="用户画像技能"))
    citations.append(
        Citation(source="rule", ref="rule:match_score", snippet="技能命中率由规则计算")
    )
    deduped: dict[str, Citation] = {}
    for citation in citations:
        deduped.setdefault(citation.ref, citation)
    return tuple(deduped.values())


def build_report_facts(
    *,
    profile: ProfileFacts,
    target_title: str,
    city: str | None,
    focus: Sequence[str],
    stats: JobMarketStats,
    requirements: Sequence[JobRequirement],
    docs: Sequence[RetrievedDoc] = (),
) -> ReportFacts:
    demands = _aggregate_demands(stats, requirements)
    gaps, matched = _skill_gaps(demands, profile)
    if demands:
        match_score = round(matched / len(demands) * 100)
    else:
        match_score = min(round(profile.completeness * 0.8), 80)

    salary = SalaryInsight(
        city=city or stats.city,
        min=stats.salary_min,
        p50=stats.salary_p50,
        max=stats.salary_max,
        sample_size=stats.sample_size,
        is_estimated=stats.sample_size < 5,
    )
    data_insufficient = stats.sample_size == 0 or not demands or stats.source_coverage < 0.3
    citations = _build_citations(stats, requirements, docs)
    return ReportFacts(
        profile=profile,
        target_title=target_title,
        city=city,
        focus=tuple(focus),
        stats=stats,
        requirements=tuple(requirements),
        docs=tuple(docs),
        gaps=gaps,
        matched=matched,
        total_demands=len(demands),
        match_score=match_score,
        salary=salary,
        citations=citations,
        data_insufficient=data_insufficient,
    )


def build_learning_facts(
    *,
    profile: ProfileFacts,
    target_title: str,
    weeks: int,
    resources: Sequence[ResourceFacts],
    known_gaps: Sequence[SkillGap] | None = None,
    stats: JobMarketStats | None = None,
    requirements: Sequence[JobRequirement] = (),
    docs: Sequence[RetrievedDoc] = (),
) -> LearningFacts:
    if known_gaps:
        gaps = tuple(known_gaps)
        data_insufficient = False
    elif stats is not None:
        report_facts = build_report_facts(
            profile=profile,
            target_title=target_title,
            city=profile.city,
            focus=(),
            stats=stats,
            requirements=requirements,
            docs=docs,
        )
        gaps = tuple(
            SkillGap(
                skill_name=gap.skill_name,
                required_level=gap.required_level,
                user_level=gap.user_level,
                priority=gap.priority,
            )
            for gap in report_facts.gaps
        )
        data_insufficient = report_facts.data_insufficient
    else:
        gaps = ()
        data_insufficient = True

    citations: list[Citation] = []
    if stats is not None and stats.sample_size > 0:
        citations.extend(_build_citations(stats, requirements, docs, include_profile=False))
    citations.append(Citation(source="profile", ref="profile:skills", snippet="用户画像技能"))
    citations.append(
        Citation(
            source="rule",
            ref="rule:skill_gaps",
            snippet="技能缺口由岗位要求与用户技能规则比对",
        )
    )
    for index, resource in enumerate(resources[:8]):
        citations.append(
            Citation(
                source="resource",
                ref=f"resource:{index}",
                snippet=neutralize_untrusted(resource.title, max_chars=300).text,
            )
        )
    deduped: dict[str, Citation] = {}
    for citation in citations:
        deduped.setdefault(citation.ref, citation)
    return LearningFacts(
        profile=profile,
        target_title=target_title,
        weeks=weeks,
        gaps=gaps,
        resources=tuple(resources),
        docs=tuple(docs),
        citations=tuple(deduped.values()),
        data_insufficient=data_insufficient,
    )
