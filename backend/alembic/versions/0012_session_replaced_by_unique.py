"""刷新令牌轮换原子性：后继关系唯一。

Revision ID: 0012_session_replaced_by_unique
Revises: 0011_job_salary_nullable
Create Date: 2026-11-06

说明：
- `replaced_by` 记录旧会话接续的后继 jti；唯一索引确保一个后继不会被两条旧会话占用，
  作为并发刷新时条件更新的最终兜底；
- 该列可空（未轮换会话为 NULL），SQLite / MySQL 的唯一索引均允许多个 NULL。
"""

from __future__ import annotations

from alembic import op

revision = "0012_session_replaced_by_unique"
down_revision = "0011_job_salary_nullable"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_user_sessions_replaced_by",
        "user_sessions",
        ["replaced_by"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_user_sessions_replaced_by", table_name="user_sessions")
