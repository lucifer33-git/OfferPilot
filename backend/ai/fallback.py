"""L3 模板/规则生成：无可用模型时的最终兜底，保证接口永远有结构化输出。"""

from __future__ import annotations

from .facts import LearningFacts, ReportFacts
from .schemas import (
    ActionPhase,
    DimensionScore,
    LearningExercise,
    LearningKnowledgePoint,
    LearningPlanDraft,
    LearningResource,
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


LEVEL_TEXT = {"BEGINNER": "入门", "INTERMEDIATE": "进阶", "ADVANCED": "高阶"}
MAX_KNOWLEDGE_POINTS = 6
# 模板兜底也必须给出结构化的知识点；这里只做“事实拼装”，不写死任何学科知识
KNOWLEDGE_POINT_MAX_KEY_POINTS = 6


def _level_text(value: str | None) -> str:
    return LEVEL_TEXT.get(value or "", "尚未记录")


def _matching_resource_title(facts: LearningFacts, skill_name: str) -> str | None:
    """只在站内资源里找来源提示；找不到返回 None，不编造资源。"""
    keyword = skill_name.casefold()
    for item in facts.resources[:8]:
        haystack = " ".join([item.title, *item.skills]).casefold()
        if keyword and keyword in haystack:
            return item.title[:160]
    return None


def _gap_knowledge_point(
    gap: SkillGap, facts: LearningFacts, index: int
) -> LearningKnowledgePoint:
    """按技能缺口拼装知识点：只使用画像与岗位事实，不虚构学科结论。"""
    required = _level_text(gap.required_level)
    current = _level_text(gap.user_level)
    priority = {"HIGH": "高", "MEDIUM": "中", "LOW": "低"}.get(gap.priority, "中")
    source_hint = _matching_resource_title(facts, gap.skill_name)
    summary = (
        f"本知识点聚焦「{gap.skill_name}」：目标岗位「{facts.target_title}」对该技能的要求为"
        f"{required}水平，当前画像记录为{current}，缺口优先级为{priority}。"
        "学习时先确认该技能的输入、输出与适用边界，再按“概念—步骤—验证”的顺序推进："
        "第一步能用自己的话说明核心术语与前置条件，第二步在真实任务中按完整步骤操作并记录每一步的判断依据，"
        "第三步用一个小练习验证结论是否成立并整理出错点。"
        "完成后应能独立解释该技能在目标岗位任务中的作用，并指出至少一个常见误用场景。"
    )
    key_points = [
        f"目标要求：{required}水平（{gap.required_level}）",
        f"当前画像：{current}",
        f"缺口优先级：{priority}",
        "至少完成 2 道练习并对照答案复盘",
        "产出一个可检查、可复述的学习记录",
    ][:KNOWLEDGE_POINT_MAX_KEY_POINTS]
    exercises = [
        LearningExercise(
            question=f"请说明「{gap.skill_name}」的定义、适用条件与关键结论。",
            answer=summary,
            explanation="参考答案即本知识点的结构化总结；若无法覆盖定义、条件、结论三部分，需要回到原始资料补齐。",
            difficulty="basic",
        ),
        LearningExercise(
            question=f"结合一个真实任务，说明「{gap.skill_name}」的操作步骤，并指出一个常见错误。",
            answer=(
                "按“输入—处理—输出”描述完整步骤，并给出可检查的产出；"
                "常见错误可以从当前画像的薄弱项、岗位要求与站内资源中的反例中找。"
            ),
            explanation="评分看三点：步骤是否完整、产出是否可检查、错误是否解释清成因与规避方式。",
            difficulty="medium",
        ),
    ]
    return LearningKnowledgePoint(
        title=f"{gap.skill_name} 的关键概念与岗位应用",
        category="concept" if index % 2 == 0 else "method",
        summary=summary,
        key_points=key_points,
        exercises=exercises,
        source_hint=source_hint,
    )


def _profile_knowledge_point(facts: LearningFacts) -> LearningKnowledgePoint:
    """技能缺口为空时的兜底知识点：聚焦画像与项目证据，而不是编造技能。"""
    completeness = facts.profile.completeness
    summary = (
        f"当前画像完整度为 {completeness}/100，"
        f"尚不足以支撑「{facts.target_title}」的个性化知识点规划。"
        "本知识点聚焦把已有经历整理成可核对的求职证据：先补齐专业、毕业年份、城市与目标岗位，"
        "再逐段梳理项目或实习的背景、个人动作、使用工具与量化结果。"
        "整理时以事实为准，每个结论都要能对应到具体任务或数据；无法量化的部分说明口径与范围，"
        "不要用形容词替代证据。完成后应能在一分钟内讲清一段经历的目标、做法与结果。"
    )
    return LearningKnowledgePoint(
        title="求职画像与项目证据梳理",
        category="method",
        summary=summary,
        key_points=[
            f"当前画像完整度：{completeness}/100",
            "补齐专业、毕业年份、城市与目标岗位",
            "每段经历写清背景、动作、工具与结果",
            "结论必须能对应到可核对的事实",
        ],
        exercises=[
            LearningExercise(
                question="列出一段项目或实习经历，并写清背景、你的动作、使用工具与可量化结果。",
                answer="按“背景—动作—工具—结果”四段式书写，结果尽量给出数字或明确口径。",
                explanation="缺少任意一段都会让面试官无法判断你的实际贡献；数字无法给出时说明统计范围。",
                difficulty="basic",
            ),
            LearningExercise(
                question="用一分钟口述同一段经历，并指出一个可以继续补强的证据。",
                answer="口述应覆盖目标、做法与结果，并明确下一处需要补充的数据或材料。",
                explanation="能在限定时间内讲清重点，说明经历已经结构化，而不是流水账。",
                difficulty="medium",
            ),
        ],
        source_hint=None,
    )


def template_learning_plan(facts: LearningFacts) -> LearningPlanDraft:
    resources = [
        LearningResource(
            title=item.title,
            resource_type=item.resource_type,
            url=item.url,
            cost_level=item.cost_level,
        )
        for item in facts.resources[:8]
    ]

    gaps = list(facts.gaps[:MAX_KNOWLEDGE_POINTS])
    if gaps:
        knowledge_points = [
            _gap_knowledge_point(gap, facts, index) for index, gap in enumerate(gaps)
        ]
        goal = (
            f"围绕「{facts.target_title}」补齐 {len(knowledge_points)} 个核心知识点："
            + "、".join(item.title.split(" ")[0] for item in knowledge_points[:4])
        )
    else:
        knowledge_points = [_profile_knowledge_point(facts)]
        goal = "先补全画像与岗位数据，再生成个性化知识点计划"

    return LearningPlanDraft(
        goal=goal[:200],
        knowledge_points=knowledge_points[:MAX_KNOWLEDGE_POINTS],
        resources=resources,
        citations=list(facts.citations[:8]),
        is_placeholder=True,
        generated_by="template",
    )
