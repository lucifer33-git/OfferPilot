"""站内 AI 助手会话与消息表。

Revision ID: 0022_assistant_chat
Revises: 0021_moderation_actions
Create Date: 2026-11-08

说明：
- 新增 `assistant_sessions` / `assistant_messages`，支撑多轮自由问答；
- 会话按 `user_id` 隔离，消息按 `session_id` 级联删除；
- 仅新增表，不改现有表结构；历史轮数由服务层裁剪，表内不设上限；
- SQLite / MySQL 均可执行，索引长度在 utf8mb4 限制内。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0022_assistant_chat"
down_revision = "0021_moderation_actions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=80), nullable=True),
        sa.Column("last_message_at", sa.DateTime(), nullable=True),
        sa.Column("message_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_assistant_sessions_user_updated",
        "assistant_sessions",
        ["user_id", "updated_at"],
        unique=False,
    )

    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("session_id", sa.String(length=36), nullable=False),
        sa.Column("role", sa.String(length=12), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("model", sa.String(length=64), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"], ["assistant_sessions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_assistant_messages_session_created",
        "assistant_messages",
        ["session_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_assistant_messages_session_created", table_name="assistant_messages"
    )
    op.drop_table("assistant_messages")
    op.drop_index(
        "ix_assistant_sessions_user_updated", table_name="assistant_sessions"
    )
    op.drop_table("assistant_sessions")
