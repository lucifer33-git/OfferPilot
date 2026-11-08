"""每日签到领额度历史表。

Revision ID: 0023_quota_check_ins
Revises: 0022_assistant_chat
Create Date: 2026-11-08

说明：
- 新增 `quota_check_ins`，按 Asia/Shanghai 自然日记录签到与实发额度；
- `(user_id, check_in_date)` 唯一约束兜底并发重复签到；
- 记录签到前后额度，可追溯「某几份额度来自哪次签到」；
- 仅新增表，不改动现有用户与简历表；SQLite / MySQL 均可执行。
- 编号顺延至 0023：`0022` 已被并行落地的站内助手迁移占用，保持单一 head。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0023_quota_check_ins"
down_revision = "0022_assistant_chat"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quota_check_ins",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("check_in_date", sa.Date(), nullable=False),
        sa.Column("quota_before", sa.Integer(), nullable=False),
        sa.Column("quota_granted", sa.Integer(), nullable=False),
        sa.Column("quota_after", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "check_in_date", name="uq_quota_check_ins_user_date"
        ),
    )
    op.create_index("ix_quota_check_ins_user_id", "quota_check_ins", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_quota_check_ins_user_id", table_name="quota_check_ins")
    op.drop_table("quota_check_ins")
