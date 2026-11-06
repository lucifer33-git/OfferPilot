"""团队招募申请表。

Revision ID: 0017_team_applications
Revises: 0016_learning_resources
Create Date: 2026-11-06

说明：
- 公开只允许 POST 提交，读取/改状态仅 ADMIN；
- `contact + created_at` 索引用于 24 小时重复提交判断；
- 状态默认 PENDING，处理人/处理时间可空，便于管理员流转。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0017_team_applications"
down_revision = "0016_learning_resources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "team_applications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("student_id_or_department", sa.String(length=120), nullable=False),
        sa.Column("roles", sa.JSON(), nullable=False),
        sa.Column("skills_experience", sa.Text(), nullable=False),
        sa.Column("weekly_hours", sa.String(length=32), nullable=False),
        sa.Column("contact", sa.String(length=120), nullable=False),
        sa.Column("portfolio_url", sa.String(length=512), nullable=True),
        sa.Column("extra_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "status", sa.String(length=16), nullable=False, server_default="PENDING"
        ),
        sa.Column("handled_by", sa.String(length=36), nullable=True),
        sa.Column("handled_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["handled_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_team_applications_status_created",
        "team_applications",
        ["status", "created_at"],
    )
    op.create_index(
        "ix_team_applications_contact_created",
        "team_applications",
        ["contact", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_team_applications_contact_created", table_name="team_applications")
    op.drop_index("ix_team_applications_status_created", table_name="team_applications")
    op.drop_table("team_applications")
