"""学习内容质量与存量治理测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.learning.importer import build_document, load_directory, upsert_documents
from app.learning.repair import (
    audit_learning_content,
    clean_stage_markdown,
    repair_learning_content,
)
from app.models import StudyPlan, StudyPlanTask


def test_build_document_rejects_stage_and_duration_body():
    body = (
        "## 分阶段学习路径\n\n"
        "**阶段 3：JavaScript 语言核心（16 小时）**\n\n"
        "掌握基本类型与引用类型。\n"
    )
    with pytest.raises(ValueError, match="阶段/时长"):
        build_document(
            {
                "id": "legacy-stage",
                "title": "旧版阶段资源",
                "category": "计算机类",
                "level": "BEGINNER",
                "status": "PUBLISHED",
            },
            body,
        )


def test_clean_stage_markdown_removes_stage_and_hours():
    body = (
        "## 分阶段学习路径\n\n"
        "**阶段 1：HTML 结构与语义（4 小时）**\n\n"
        "掌握 `header` 与 `nav` 的使用场景。\n"
    )
    cleaned = clean_stage_markdown(body)

    assert "分阶段学习路径" not in cleaned
    assert "阶段 1" not in cleaned
    assert "4 小时" not in cleaned
    assert "### HTML 结构与语义" in cleaned


@pytest.mark.asyncio
async def test_repair_backfills_legacy_task_and_audit_passes(session_factory, user_factory):
    documents, _skipped = load_directory(Path("data/learning"))
    async with session_factory() as session:
        await upsert_documents(session, documents, refresh=True)

    me = await user_factory(phone="13900000088")
    async with session_factory() as session:
        plan = StudyPlan(
            user_id=me["id"],
            title="旧版学习计划",
            target_job_title="前端开发工程师",
            horizon_weeks=4,
            status="ACTIVE",
            generated_by="rule-based",
        )
        session.add(plan)
        await session.flush()
        session.add(
            StudyPlanTask(
                plan_id=plan.id,
                week_index=1,
                sort_order=0,
                title="阶段 3：JavaScript 语言核心（16 小时）",
                description="掌握基本类型与引用类型、`==` 与 `===`、作用域与闭包。",
                estimated_hours=16,
                skill_name="HTML",
                status="TODO",
                priority="HIGH",
            )
        )
        session.add(
            StudyPlanTask(
                plan_id=plan.id,
                week_index=2,
                sort_order=1,
                title="阶段 5：面试冲刺（8 小时）",
                description="熟悉常见面试流程。",
                estimated_hours=8,
                skill_name="不存在的技能",
                status="TODO",
                priority="LOW",
            )
        )
        await session.commit()

    async with session_factory() as session:
        before = await audit_learning_content(session)
        assert before.resources_with_stage == 0
        assert before.tasks_without_points_and_stage == 2

        result = await repair_learning_content(session)
        assert result["tasks_backfilled"] == 1
        assert result["tasks_marked"] == 1

        after = await audit_learning_content(session)
        assert after.ok, after.as_dict()
        assert after.tasks_without_points_and_stage == 0

        # 重复执行不应再产生任何修改
        again = await repair_learning_content(session)
        assert again["resources_fixed"] == 0
        assert again["tasks_backfilled"] == 0
        assert again["tasks_marked"] == 0

        task = (
            await session.execute(
                StudyPlanTask.__table__.select().where(
                    StudyPlanTask.title == "JavaScript 语言核心"
                )
            )
        ).first()
        assert task is not None
        assert len(task.key_points or []) >= 3
        assert "小时" not in (task.summary or "")
