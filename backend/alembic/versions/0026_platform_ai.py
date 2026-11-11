"""平台级 AI 算力配置、用量与审计表。

Revision ID: 0026_platform_ai
Revises: 0025_community_comment_likes
Create Date: 2026-11-11

说明：
- `platform_ai_configs`：单行全局配置，`scope` 唯一约束避免多份；
- `platform_ai_usage`：按用户 + UTC 自然日聚合，支撑全局日预算与 Top N；
- `platform_ai_config_audits`：只记录改动字段名与操作人（脱敏学号），不记录密钥值；
- 仅新增表，不改动 `user_ai_configs`，现有 BYOK 逻辑与索引保持不变。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0026_platform_ai"
down_revision = "0025_community_comment_likes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_ai_configs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("base_url", sa.String(length=255), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("api_key_cipher", sa.Text(), nullable=True),
        sa.Column("key_hint", sa.String(length=8), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by_student_id", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("scope", name="uq_platform_ai_configs_scope"),
    )

    op.create_table(
        "platform_ai_usage",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("call_count", sa.Integer(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "usage_date", name="uq_platform_ai_usage_user_date"
        ),
    )
    op.create_index(
        "ix_platform_ai_usage_user_id", "platform_ai_usage", ["user_id"]
    )
    op.create_index(
        "ix_platform_ai_usage_date", "platform_ai_usage", ["usage_date"]
    )

    op.create_table(
        "platform_ai_config_audits",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("actor_student_id", sa.String(length=32), nullable=True),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("changed_fields", sa.Text(), nullable=False),
        sa.Column("source_ip", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_platform_ai_config_audits_created_at",
        "platform_ai_config_audits",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_platform_ai_config_audits_created_at",
        table_name="platform_ai_config_audits",
    )
    op.drop_table("platform_ai_config_audits")
    op.drop_index("ix_platform_ai_usage_date", table_name="platform_ai_usage")
    op.drop_index("ix_platform_ai_usage_user_id", table_name="platform_ai_usage")
    op.drop_table("platform_ai_usage")
    op.drop_table("platform_ai_configs")
