"""后处理：用系统事实覆盖模型输出中的数字与资源，防止编造。

- 薪资、匹配分、资源列表由代码回填；
- 引用只保留事实白名单中的 ref，并补齐最低引用；
- 数据不足时强制 `is_placeholder=True`。
"""

from __future__ import annotations

from .facts import LearningFacts, ReportFacts
from .schemas import Citation, LearningPlanDraft, LearningResource, ReportDraft


def _filter_citations(
    proposed: list[Citation], authoritative: tuple[Citation, ...]
) -> list[Citation]:
    allowed = {item.ref: item for item in authoritative}
    kept: list[Citation] = []
    seen: set[str] = set()
    for citation in proposed:
        if citation.ref in allowed and citation.ref not in seen:
            kept.append(citation)
            seen.add(citation.ref)
    for citation in authoritative:
        if len(kept) >= 1:
            break
        if citation.ref not in seen:
            kept.append(citation)
            seen.add(citation.ref)
    return kept[:8]


def normalize_report(draft: ReportDraft, facts: ReportFacts) -> ReportDraft:
    risk_notes = list(draft.risk_notes)
    placeholder = draft.is_placeholder or facts.data_insufficient
    if facts.data_insufficient:
        note = "岗位样本不足，结论仅作方向参考"
        if not any("样本不足" in item for item in risk_notes):
            risk_notes.append(note)
    return draft.model_copy(
        update={
            "match_score": facts.match_score,
            "salary_insight": facts.salary,
            "citations": _filter_citations(draft.citations, facts.citations),
            "risk_notes": risk_notes[:5],
            "is_placeholder": placeholder,
            "generated_by": "llm",
        }
    )


def normalize_learning(draft: LearningPlanDraft, facts: LearningFacts) -> LearningPlanDraft:
    resources = [
        LearningResource(
            title=item.title,
            resource_type=item.resource_type,
            url=item.url,
            cost_level=item.cost_level,
        )
        for item in facts.resources[:8]
    ]
    placeholder = draft.is_placeholder or facts.data_insufficient or not resources
    return draft.model_copy(
        update={
            "total_weeks": facts.weeks,
            "resources": resources,
            "citations": _filter_citations(draft.citations, facts.citations),
            "is_placeholder": placeholder,
            "generated_by": "llm",
        }
    )
