"""学习规划：计划与周任务（规则化生成，预留 AI 挂载点）。

Revision ID: 0007_study_plans
Revises: 0006_market_stats
Create Date: 2026-11-04
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_study_plans"
down_revision: str | None = "0006_market_stats"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "study_plans",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("target_job_id", sa.String(length=36), nullable=True),
        sa.Column("target_job_title", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("horizon_weeks", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column(
            "generated_by", sa.String(length=32), nullable=False, server_default="rule-based"
        ),
        sa.Column("gap_summary", sa.JSON(), nullable=False),
        sa.Column("ai_trace", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_job_id"], ["jobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_study_plans_user_id", "study_plans", ["user_id"], unique=False)
    op.create_index("ix_study_plans_status", "study_plans", ["status"], unique=False)
    op.create_index(
        "ix_study_plans_user_status_created",
        "study_plans",
        ["user_id", "status", "created_at"],
        unique=False,
    )

    op.create_table(
        "study_plan_tasks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("plan_id", sa.String(length=36), nullable=False),
        sa.Column("week_index", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("skill_code", sa.String(length=32), nullable=True),
        sa.Column("skill_name", sa.String(length=64), nullable=True),
        sa.Column("required_level", sa.String(length=16), nullable=True),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="MEDIUM"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="TODO"),
        sa.Column("estimated_hours", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["study_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id", "sort_order", name="uq_study_plan_tasks_order"),
    )
    op.create_index("ix_study_plan_tasks_plan_id", "study_plan_tasks", ["plan_id"], unique=False)
    op.create_index(
        "ix_study_plan_tasks_plan_week",
        "study_plan_tasks",
        ["plan_id", "week_index", "sort_order"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_study_plan_tasks_plan_week", table_name="study_plan_tasks")
    op.drop_index("ix_study_plan_tasks_plan_id", table_name="study_plan_tasks")
    op.drop_table("study_plan_tasks")
    op.drop_index("ix_study_plans_user_status_created", table_name="study_plans")
    op.drop_index("ix_study_plans_status", table_name="study_plans")
    op.drop_index("ix_study_plans_user_id", table_name="study_plans")
    op.drop_table("study_plans")
