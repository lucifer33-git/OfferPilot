"""学习规划：计划主表 + 知识点任务。

MVP 口径：
- 规则化生成（技能差距 → 知识点 + 总结 + 练习），预留 `generated_by` / `ai_trace` 字段；
- 状态机：计划 ACTIVE / ARCHIVED；任务 TODO / DOING / DONE；
- 所有查询按 `user_id` 归属过滤，不暴露他人计划；
- `estimated_hours` / `week_index` 仅保留给历史数据：新任务固定写 0 / 1，不再对外输出。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

STUDY_PLAN_STATUSES = ("GENERATING", "ACTIVE", "FAILED", "ARCHIVED")
STUDY_TASK_STATUSES = ("TODO", "DOING", "DONE")
STUDY_PRIORITIES = ("HIGH", "MEDIUM", "LOW")
# 知识点类型：概念 / 方法 / 计算 / 应用 / 易错点
KNOWLEDGE_POINT_CATEGORIES = (
    "concept",
    "method",
    "calculation",
    "application",
    "common_error",
)
EXERCISE_DIFFICULTIES = ("basic", "medium", "hard")


class StudyPlan(TimestampMixin, Base):
    __tablename__ = "study_plans"
    __table_args__ = (
        Index("ix_study_plans_user_status_created", "user_id", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    target_job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    target_job_title: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    horizon_weeks: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default="ACTIVE", index=True, nullable=False
    )
    generated_by: Mapped[str] = mapped_column(
        String(32), default="rule-based", nullable=False
    )
    # 差距摘要：技能项、命中率、资料完整度，供前端直接展示
    gap_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    # 预留给 AI 生成的可追溯信息（prompt 版本 / 模型 / 耗时），当前为 NULL
    ai_trace: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class StudyPlanTask(TimestampMixin, Base):
    __tablename__ = "study_plan_tasks"
    __table_args__ = (
        Index("ix_study_plan_tasks_plan_week", "plan_id", "week_index", "sort_order"),
        UniqueConstraint("plan_id", "sort_order", name="uq_study_plan_tasks_order"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    plan_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("study_plans.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    week_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    # description 历史字段：旧数据用它承载段落；新数据为空，正文在 summary
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # 知识点类型：concept / method / calculation / application / common_error
    category: Mapped[str] = mapped_column(
        String(16), default="concept", nullable=False
    )
    # 知识点总结（真实内容，至少 150 字）；历史行可能为空，读取时兜底
    summary: Mapped[str | None] = mapped_column(Text, default="", nullable=True)
    # 3–6 条要点短句
    key_points: Mapped[list | None] = mapped_column(JSON, default=list, nullable=True)
    # 至少 2 道练习：{question, answer, explanation, difficulty}
    exercises: Mapped[list | None] = mapped_column(JSON, default=list, nullable=True)
    # 站内学习资源标题；没有则为空
    source_hint: Mapped[str | None] = mapped_column(String(160), nullable=True)
    skill_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    skill_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    required_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    priority: Mapped[str] = mapped_column(String(16), default="MEDIUM", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="TODO", nullable=False)
    # 仅保留给历史数据；新任务固定写 0，不再对外输出
    estimated_hours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


__all__ = [
    "EXERCISE_DIFFICULTIES",
    "KNOWLEDGE_POINT_CATEGORIES",
    "STUDY_PLAN_STATUSES",
    "STUDY_PRIORITIES",
    "STUDY_TASK_STATUSES",
    "StudyPlan",
    "StudyPlanTask",
]
