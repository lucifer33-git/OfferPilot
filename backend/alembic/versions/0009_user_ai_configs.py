"""用户自带模型配置（BYOK）。

Revision ID: 0009_user_ai_configs
Revises: 0008_messaging
Create Date: 2026-11-04

说明：
- `api_key_cipher` 为 Fernet 密文（Text），明文密钥不入库；
- `key_hint` 仅存后四位，用于前端展示；
- 用量字段按 UTC 自然日重置（`daily_date`），跨库只用普通列与原子 UPDATE。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009_user_ai_configs"
down_revision: str | None = "0008_messaging"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_ai_configs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("base_url", sa.String(length=255), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("api_key_cipher", sa.Text(), nullable=True),
        sa.Column("key_hint", sa.String(length=8), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column("call_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("token_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("daily_date", sa.Date(), nullable=True),
        sa.Column("daily_calls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("daily_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_user_ai_configs_user_id"),
    )
    op.create_index("ix_user_ai_configs_user_id", "user_ai_configs", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_user_ai_configs_user_id", table_name="user_ai_configs")
    op.drop_table("user_ai_configs")
