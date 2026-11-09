"""社区评论点赞关系表。

Revision ID: 0025_community_comment_likes
Revises: 0024_community_post_likes
Create Date: 2026-11-09

说明：
- 新增 `community_comment_likes`，记录「谁点赞了哪条评论」；
- `(comment_id, user_id)` 唯一约束兜底并发重复点赞，重复请求不会重复计数；
- 评论点赞数不冗余存储：单篇帖子的评论量有限，详情接口按评论 ID 一次分组聚合，
  避免再给 `community_comments` 加计数列与同步逻辑；
- 仅新增表，不改动帖子 / 评论表；SQLite / MySQL 均可执行。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0025_community_comment_likes"
down_revision = "0024_community_post_likes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "community_comment_likes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("comment_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["comment_id"], ["community_comments.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "comment_id", "user_id", name="uq_community_comment_likes_comment_user"
        ),
    )
    op.create_index(
        "ix_community_comment_likes_user_created",
        "community_comment_likes",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_community_comment_likes_user_created", table_name="community_comment_likes"
    )
    op.drop_table("community_comment_likes")
