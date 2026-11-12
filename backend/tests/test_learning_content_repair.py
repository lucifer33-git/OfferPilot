"""学习内容质量与存量治理测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.learning.importer import build_document, load_directory, upsert_documents
from app.learning.repair import (
    audit_learning_content,
    clean_stage_markdown,
    repair_learning_content,
)
from app.models import LearningResource, StudyPlan, StudyPlanTask


def _load_script():
    """按文件路径加载治理脚本（scripts 不是包，不能直接 import）。"""
    path = Path(__file__).resolve().parents[1] / "scripts" / "repair_learning_content.py"
    spec = importlib.util.spec_from_file_location("repair_learning_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


@pytest.mark.asyncio
async def test_repair_keeps_empty_description_not_null(session_factory, user_factory):
    """线上回归：description 为空串的老任务不能被写成 None，且可重复执行。"""
    me = await user_factory(phone="13900000089")
    async with session_factory() as session:
        plan = StudyPlan(
            user_id=me["id"],
            title="空描述旧计划",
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
                title="旧知识点",
                description="",
                key_points=[],
                exercises=[],
                status="TODO",
                priority="MEDIUM",
            )
        )
        await session.commit()

    async with session_factory() as session:
        first = await repair_learning_content(session)
        assert first["tasks_backfilled"] == 0
        assert first["tasks_marked"] == 1

        task = await session.scalar(select(StudyPlanTask))
        assert task is not None
        assert task.description == ""
        assert task.description is not None
        assert task.key_points in (None, [])

        second = await repair_learning_content(session)
        assert second["resources_fixed"] == 0
        assert second["tasks_backfilled"] == 0
        assert second["tasks_marked"] == 0
        assert task.description == ""


@pytest.mark.asyncio
async def test_apply_logs_import_counts_when_repair_fails(
    session_factory, monkeypatch, caplog
):
    """import 先提交、repair 再失败：导入计数要有日志，异常必须向上抛。"""
    script = _load_script()
    monkeypatch.setattr(script, "SessionLocal", session_factory)

    async def _boom(_session):
        raise RuntimeError("repair failed")

    monkeypatch.setattr(script, "repair_learning_content", _boom)

    with (
        caplog.at_level("INFO", logger="repair_learning_script"),
        pytest.raises(RuntimeError, match="repair failed"),
    ):
        await script.run(Path("data/learning"), apply=True)

    assert "学习资源导入完成" in caplog.text
    assert "导入结果已提交" in caplog.text

    # 导入已提交：即使 repair 失败，正文也已落库
    async with session_factory() as session:
        total = await session.scalar(select(func.count()).select_from(LearningResource))
        assert total == 60
