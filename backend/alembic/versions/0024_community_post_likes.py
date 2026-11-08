"""社区帖子点赞关系表。

Revision ID: 0024_community_post_likes
Revises: 0023_quota_check_ins
Create Date: 2026-11-08

说明：
- 新增 `community_post_likes`，记录「谁点赞了哪篇帖子」；
- `(post_id, user_id)` 唯一约束兜底并发重复点赞，重复请求不会重复计数；
- 点赞总数仍冗余在 `community_posts.like_count`（列表页免聚合查询），
  写入方在事务内同步维护，唯一约束保证不会重复自增；
- 仅新增表，不改动现有帖子表；SQLite / MySQL 均可执行。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0024_community_post_likes"
down_revision = "0023_quota_check_ins"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "community_post_likes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("post_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["post_id"], ["community_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "post_id", "user_id", name="uq_community_post_likes_post_user"
        ),
    )
    op.create_index(
        "ix_community_post_likes_user_created",
        "community_post_likes",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_community_post_likes_user_created", table_name="community_post_likes"
    )
    op.drop_table("community_post_likes")
