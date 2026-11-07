"""资料需求反馈：补充说明与运营状态。

Revision ID: 0019_learning_resource_requests
Revises: 0018_job_skill_profiles
Create Date: 2026-11-07

说明：
- 复用 `learning_demand_feedback`，新增 `note` / `status` 两列；
- `source=RESOURCE_REQUEST` 表示学生主动提交的资料需求，学习规划自动写入仍为 `STUDY_PLAN`；
- 列长度均在 utf8mb4 索引限制内，SQLite / MySQL 均可执行。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0019_learning_resource_requests"
down_revision = "0018_job_skill_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("learning_demand_feedback") as batch:
        batch.add_column(
            sa.Column("note", sa.String(length=500), nullable=False, server_default="")
        )
        batch.add_column(
            sa.Column(
                "status", sa.String(length=16), nullable=False, server_default="PENDING"
            )
        )
        batch.create_index(
            "ix_learning_demand_source_status",
            ["source", "status", "created_at"],
        )


def downgrade() -> None:
    with op.batch_alter_table("learning_demand_feedback") as batch:
        batch.drop_index("ix_learning_demand_source_status")
        batch.drop_column("status")
        batch.drop_column("note")
