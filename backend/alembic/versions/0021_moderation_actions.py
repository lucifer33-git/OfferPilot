"""人工审核处置留痕表。

Revision ID: 0021_moderation_actions
Revises: 0020_school_roles_feedback
Create Date: 2026-11-08

说明：
- 新增 `moderation_actions`，记录管理员对帖子/评论的通过、驳回、下架动作；
- 冗余学校快照与作者 ID，支持 SCHOOL_ADMIN 按本校隔离查询；
- 仅新增表，不改动现有 `community_posts` / `community_comments` / `moderation_records`；
- SQLite / MySQL 均可执行，索引长度在 utf8mb4 限制内。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0021_moderation_actions"
down_revision = "0020_school_roles_feedback"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "moderation_actions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("content_type", sa.String(length=16), nullable=False),
        sa.Column("content_id", sa.String(length=36), nullable=False),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("author_id", sa.String(length=36), nullable=True),
        sa.Column("school_code", sa.String(length=32), nullable=True),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("old_status", sa.String(length=16), nullable=False),
        sa.Column("new_status", sa.String(length=16), nullable=False),
        sa.Column("reason", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("source_ip", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_moderation_actions_content",
        "moderation_actions",
        ["content_type", "content_id", "created_at"],
    )
    op.create_index(
        "ix_moderation_actions_actor_created",
        "moderation_actions",
        ["actor_id", "created_at"],
    )
    op.create_index(
        "ix_moderation_actions_school_created",
        "moderation_actions",
        ["school_code", "created_at"],
    )


def downgrade() -> None:
    for name in (
        "ix_moderation_actions_school_created",
        "ix_moderation_actions_actor_created",
        "ix_moderation_actions_content",
    ):
        op.drop_index(name, table_name="moderation_actions")
    op.drop_table("moderation_actions")
