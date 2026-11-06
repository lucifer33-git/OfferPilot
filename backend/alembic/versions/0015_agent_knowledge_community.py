"""Agent 知识库、社区发帖/评论与内容审核留痕。

Revision ID: 0015_agent_knowledge_community
Revises: 0014_tech_frontier_repos
Create Date: 2026-11-06

说明：
- 知识条目使用 slug 唯一键，种子脚本可幂等 upsert；
- 审核记录不与非公开内容建外键，保证 block 内容不落库时仍可申诉；
- 时间统一 UTC naive DATETIME，与现有表保持一致。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0015_agent_knowledge_community"
down_revision = "0014_tech_frontier_repos"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_knowledge_entries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=128), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("keywords", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column("version", sa.String(length=16), nullable=False, server_default="1.0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_agent_knowledge_slug"),
    )
    op.create_index("ix_agent_knowledge_slug", "agent_knowledge_entries", ["slug"])
    op.create_index("ix_agent_knowledge_category", "agent_knowledge_entries", ["category"])
    op.create_index(
        "ix_agent_knowledge_category_status",
        "agent_knowledge_entries",
        ["category", "status"],
    )

    op.create_table(
        "community_posts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="PUBLISHED"),
        sa.Column("reply_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("like_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_community_posts_status_created", "community_posts", ["status", "created_at"]
    )
    op.create_index("ix_community_posts_user", "community_posts", ["user_id"])

    op.create_table(
        "community_comments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("post_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="PUBLISHED"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["post_id"], ["community_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_community_comments_post_created",
        "community_comments",
        ["post_id", "created_at"],
    )

    op.create_table(
        "moderation_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("content_type", sa.String(length=16), nullable=False),
        sa.Column("content_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("decision", sa.String(length=8), nullable=False),
        sa.Column("reason_code", sa.String(length=32), nullable=False),
        sa.Column("reason_text", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("model", sa.String(length=64), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_kind", sa.String(length=32), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("excerpt", sa.String(length=220), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_moderation_content", "moderation_records", ["content_type", "content_id"]
    )
    op.create_index(
        "ix_moderation_user_created", "moderation_records", ["user_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("moderation_records")
    op.drop_table("community_comments")
    op.drop_index("ix_community_posts_user", table_name="community_posts")
    op.drop_index("ix_community_posts_status_created", table_name="community_posts")
    op.drop_table("community_posts")
    op.drop_table("agent_knowledge_entries")
