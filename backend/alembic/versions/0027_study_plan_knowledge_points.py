"""学习规划任务改为知识点结构。

Revision ID: 0027_study_plan_knowledge_points
Revises: 0026_platform_ai
Create Date: 2026-11-11

说明：
- 新增 category / summary / key_points / exercises / source_hint 五列；
- `estimated_hours` 与 `week_index` 保留，供历史数据渲染，不再写新值；
- 新增列均有默认值，旧记录可直接读取，不会因缺列报错。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0027_study_plan_knowledge_points"
down_revision = "0026_platform_ai"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "study_plan_tasks",
        sa.Column(
            "category",
            sa.String(length=16),
            nullable=False,
            server_default="concept",
        ),
    )
    op.add_column(
        "study_plan_tasks",
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "study_plan_tasks",
        sa.Column("key_points", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "study_plan_tasks",
        sa.Column("exercises", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "study_plan_tasks",
        sa.Column("source_hint", sa.String(length=160), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("study_plan_tasks", "source_hint")
    op.drop_column("study_plan_tasks", "exercises")
    op.drop_column("study_plan_tasks", "key_points")
    op.drop_column("study_plan_tasks", "summary")
    op.drop_column("study_plan_tasks", "category")
