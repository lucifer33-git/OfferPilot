"""学习规划新结构：schema 约束与提示词约束。"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from ai.prompts import LEARNING_HUMAN, LEARNING_PROMPT, LEARNING_SYSTEM
from ai.schemas import LearningExercise, LearningKnowledgePoint, LearningPlanDraft

LONG_SUMMARY = (
    "会计恒等式是资产等于负债加所有者权益，它约束了资产负债表在任一报表日的平衡关系。"
    "借贷记账方向由账户性质决定：资产与费用类增加记借方，负债、所有者权益与收入类增加记贷方。"
    "判断分录时先确认业务影响的两类账户，再分别写出借贷方向，最后检查借贷金额是否相等。"
    "期末结转后要用试算平衡验证全部账户的借方合计与贷方合计一致；若不一致，"
    "优先排查漏记、重记、方向写反与金额抄错四类问题，而不是直接调整报表。"
)


def _exercise(question: str = "题干") -> LearningExercise:
    return LearningExercise(
        question=question,
        answer="参考答案",
        explanation="解析",
        difficulty="basic",
    )


def _point(**overrides) -> LearningKnowledgePoint:
    payload = {
        "title": "会计恒等式与借贷记账方向",
        "category": "concept",
        "summary": LONG_SUMMARY,
        "key_points": ["资产 = 负债 + 所有者权益", "资产增加记借方", "负债增加记贷方"],
        "exercises": [_exercise("第一题"), _exercise("第二题")],
        "source_hint": None,
    }
    payload.update(overrides)
    return LearningKnowledgePoint(**payload)


def test_knowledge_point_accepts_full_structure():
    point = _point()
    assert point.category == "concept"
    assert len(point.summary) >= 150
    assert len(point.exercises) == 2


def test_summary_shorter_than_150_is_rejected():
    with pytest.raises(ValidationError):
        _point(summary="太短的总结，只写了几个字。")


@pytest.mark.parametrize("filler", ["了解该知识点", "熟悉本模块", "掌握相关方法"])
def test_summary_with_filler_sentence_is_rejected(filler: str):
    with pytest.raises(ValidationError):
        _point(summary=filler)


def test_summary_mentions_filler_verbs_in_specific_content_is_accepted():
    """「掌握 HTTP 缓存协商」属于具体内容，不能因为含「掌握」就被误杀。"""
    point = _point(summary=LONG_SUMMARY + "需要掌握 HTTP 缓存协商中 ETag 与 max-age 的取舍。")
    assert "掌握 HTTP 缓存协商" in point.summary


def test_key_point_accepts_120_chars():
    point = _point(key_points=["要点一", "要点二", "要" * 120])
    assert len(point.key_points[2]) == 120


def test_key_point_over_limit_is_rejected():
    with pytest.raises(ValidationError):
        _point(key_points=["要点一", "要点二", "要" * 121])


def test_requires_at_least_two_exercises():
    with pytest.raises(ValidationError):
        _point(exercises=[_exercise("只有一题")])


def test_requires_three_to_six_key_points():
    with pytest.raises(ValidationError):
        _point(key_points=["只有一条"])
    with pytest.raises(ValidationError):
        _point(key_points=[f"要点{i}" for i in range(7)])


def test_invalid_category_is_rejected():
    with pytest.raises(ValidationError):
        _point(category="stage")


def test_plan_has_no_duration_fields():
    draft = LearningPlanDraft(
        goal="按知识点补齐",
        knowledge_points=[_point()],
        is_placeholder=False,
    )
    dumped = draft.model_dump()
    assert "total_weeks" not in dumped
    assert "phases" not in dumped
    assert dumped["schema_version"] == "v2"
    assert len(dumped["knowledge_points"][0]["exercises"]) == 2


def test_prompt_requires_knowledge_points_and_exercises():
    assert "知识点" in LEARNING_SYSTEM
    assert "至少 150 字" in LEARNING_SYSTEM
    assert "exercises" in LEARNING_SYSTEM
    assert "了解" in LEARNING_SYSTEM  # 以禁止清单形式出现
    assert "禁止输出任何时长" in LEARNING_SYSTEM
    assert "total_weeks" in LEARNING_SYSTEM  # 明确列为禁止字段
    assert "knowledge_points" in LEARNING_HUMAN


def test_prompt_has_no_duration_variables_and_can_render():
    assert "{weeks}" not in LEARNING_SYSTEM
    assert "weeks" not in LEARNING_HUMAN
    assert '"total_weeks":' not in LEARNING_SYSTEM
    assert '"phases":' not in LEARNING_SYSTEM
    assert '"knowledge_points":' in LEARNING_SYSTEM
    messages = LEARNING_PROMPT.format_messages(
        target_title="会计",
        facts_json="{}",
    )
    assert any("会计" in message.content for message in messages)
