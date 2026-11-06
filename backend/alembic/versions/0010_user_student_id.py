"""用户学号字段（公测学号直注通道）。

Revision ID: 0010_user_student_id
Revises: 0009_user_ai_configs
Create Date: 2026-11-05

口径：
- `student_id` 唯一、可空：手机号注册用户没有学号，存量数据不受影响；
- `phone` 改为可空：学号直注用户绕过短信服务商，不强制绑定手机号；
- 学号属于 PII：唯一索引用于防重复注册，日志与响应一律脱敏。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010_user_student_id"
down_revision: str | None = "0009_user_ai_configs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("student_id", sa.String(length=32), nullable=True))
    # SQLite 不支持 ALTER COLUMN DROP NOT NULL，batch 模式在 SQLite 下重建表，
    # MySQL 下仍走普通 ALTER，保证本地与生产迁移一致。
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "phone",
            existing_type=sa.String(length=11),
            nullable=True,
        )
    op.create_index("ix_users_student_id", "users", ["student_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_users_student_id", table_name="users")
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "phone",
            existing_type=sa.String(length=11),
            nullable=False,
        )
    op.drop_column("users", "student_id")
