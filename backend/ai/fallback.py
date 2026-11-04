"""L3 模板/规则生成：无可用模型时的最终兜底，保证接口永远有结构化输出。"""

from __future__ import annotations

from .facts import LearningFacts, ReportFacts
from .schemas import (
    ActionPhase,
    DimensionScore,
    LearningPhase,
    LearningPlanDraft,
    LearningResource,
    LearningTask,
    ReportDraft,
    SalaryInsight,
    SkillGap,
)


def template_report(facts: ReportFacts) -> ReportDraft:
    gap_names = [gap.skill_name for gap in facts.gaps[:3]]
    if facts.data_insufficient:
        summary = (
            f"岗位样本不足（样本 {facts.stats.sample_size} 条），以下为基于画像与规则的占位报告："
            f"面向「{facts.target_title}」尚未形成可引用的市场结论，建议先补充岗位数据。"
        )
    else:
        summary = (
            f"面向「{facts.target_title}」：岗位样本 {facts.stats.sample_size} 条，"
            f"技能命中 {facts.matched}/{facts.total_demands}，"
            f"主要缺口为{'、'.join(gap_names) if gap_names else '暂无明显缺口'}。"
        )

    dimensions = [
        DimensionScore(
            name="专业技能",
            score=facts.match_score,
            comment=(
                f"命中 {facts.matched}/{facts.total_demands} 项要求"
                if facts.total_demands
                else "缺少岗位技能数据，按资料完整度估算"
            ),
        ),
        DimensionScore(
            name="资料完整度",
            score=facts.profile.completeness,
            comment=f"当前画像完整度 {facts.profile.completeness}/100",
        ),
        DimensionScore(
            name="项目经历",
            score=min(100, 40 + len(facts.profile.project_highlights) * 20),
            comment=(
                "已有可引用项目亮点"
                if facts.profile.project_highlights
                else "建议补充 1 段可量化项目"
            ),
        ),
    ]

    action_plan: list[ActionPhase] = []
    if facts.gaps:
        action_plan.append(
            ActionPhase(
                phase="第 1–2 周",
                actions=[
                    f"补齐 {gap.skill_name}（目标 {gap.required_level}）"
                    for gap in facts.gaps[:3]
                ],
            )
        )
    action_plan.append(
        ActionPhase(
            phase="第 3–4 周",
            actions=[
                "把项目成果改写为可量化指标（性能 / 用户量 / 提效比例）",
                "按目标岗位准备 2 个 STAR 面试案例",
            ],
        )
    )

    risk_notes: list[str] = []
    if facts.data_insufficient:
        risk_notes.append("岗位样本或覆盖率不足，结论仅作方向参考，不作为事实依据")
    if facts.match_score < 60:
        risk_notes.append("技能命中率偏低，建议先补齐高优先级缺口再投递")
    if not risk_notes:
        risk_notes.append("本结果为规则模板输出，建议结合真实 JD 与面试反馈复核")

    return ReportDraft(
        summary=summary,
        match_score=facts.match_score,
        dimensions=dimensions,
        skill_gaps=[
            SkillGap(
                skill_name=gap.skill_name,
                required_level=gap.required_level,
                user_level=gap.user_level,
                priority=gap.priority,
            )
            for gap in facts.gaps[:8]
        ],
        action_plan=action_plan,
        salary_insight=SalaryInsight(
            city=facts.salary.city,
            min=facts.salary.min,
            p50=facts.salary.p50,
            max=facts.salary.max,
            sample_size=facts.salary.sample_size,
            is_estimated=facts.salary.is_estimated,
        ),
        risk_notes=risk_notes[:5],
        citations=list(facts.citations[:8]),
        is_placeholder=True,
        generated_by="template",
    )


def _split_weeks(weeks: int, parts: int) -> list[tuple[int, int]]:
    parts = max(1, parts)
    chunk = max(1, weeks // parts)
    result: list[tuple[int, int]] = []
    start = 1
    for index in range(parts):
        end = weeks if index == parts - 1 else min(weeks, start + chunk - 1)
        result.append((start, end))
        start = end + 1
    return result


def template_learning_plan(facts: LearningFacts) -> LearningPlanDraft:
    gaps = list(facts.gaps[:6])
    resources = [
        LearningResource(
            title=item.title,
            resource_type=item.resource_type,
            url=item.url,
            cost_level=item.cost_level,
        )
        for item in facts.resources[:8]
    ]

    if gaps:
        groups = [gaps[index : index + 2] for index in range(0, min(len(gaps), 6), 2)]
        ranges = _split_weeks(facts.weeks, len(groups))
        phases: list[LearningPhase] = []
        for (start, end), group in zip(ranges, groups, strict=False):
            phases.append(
                LearningPhase(
                    week_range=f"第 {start}–{end} 周",
                    focus="补齐 " + "、".join(item.skill_name for item in group),
                    tasks=[
                        LearningTask(
                            title=f"{item.skill_name} 基础与实战练习",
                            skill=item.skill_name,
                            estimated_hours=6,
                            success_criteria=f"能独立完成一个使用 {item.skill_name} 的小项目或练习",
                        )
                        for item in group
                    ],
                    milestone="完成阶段练习并整理成可展示的项目片段",
                )
            )
        goal = f"{facts.weeks} 周内补齐「{facts.target_title}」所需的核心技能：{gaps[0].skill_name}"
    else:
        start, end = _split_weeks(facts.weeks, 1)[0]
        phases = [
            LearningPhase(
                week_range=f"第 {start}–{end} 周",
                focus="补全画像与项目证据",
                tasks=[
                    LearningTask(
                        title="补全至少 3 段项目或实习经历",
                        skill="项目复盘",
                        estimated_hours=8,
                        success_criteria="形成可量化的项目成果描述",
                    )
                ],
                milestone="画像完整度提升到 60 分以上后再制定技能计划",
            )
        ]
        goal = "先补全画像与岗位数据，再生成个性化学习计划"

    return LearningPlanDraft(
        goal=goal[:200],
        total_weeks=facts.weeks,
        phases=phases[:4],
        resources=resources,
        citations=list(facts.citations[:8]),
        is_placeholder=True,
        generated_by="template",
    )
