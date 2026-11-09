"""Agent 知识库与内容审核留痕。

设计取舍：
- 知识条目结构化存储，`tags` / `keywords` 用于本地检索；不引入向量库，离线可用；
- 审核记录独立成表且不与帖子/评论建外键：被 block 的内容不会落库，仍需留痕申诉；
- 只存脱敏后的摘要与哈希，不存密钥、不存完整原文副本。
"""

from __future__ import annotations

import uuid

from sqlalchemy import JSON, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

KNOWLEDGE_CATEGORIES = (
    "PRODUCT",
    "DATA_METRIC",
    "FAQ",
    "BOUNDARY",
    "LEARNING_RESOURCE",
)
KNOWLEDGE_STATUSES = ("ACTIVE", "ARCHIVED")
MODERATION_DECISIONS = ("allow", "flag", "block")
MODERATION_CONTENT_TYPES = ("POST", "COMMENT")


class AgentKnowledgeEntry(TimestampMixin, Base):
    __tablename__ = "agent_knowledge_entries"
    __table_args__ = (
        Index("ix_agent_knowledge_category_status", "category", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # 稳定业务键，便于种子脚本幂等 upsert
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)
    version: Mapped[str] = mapped_column(String(16), default="1.0", nullable=False)


class ModerationRecord(TimestampMixin, Base):
    __tablename__ = "moderation_records"
    __table_args__ = (
        Index("ix_moderation_content", "content_type", "content_id"),
        Index("ix_moderation_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    content_type: Mapped[str] = mapped_column(String(16), nullable=False)
    # 写入前先生成内容 ID，block 时内容不落库也能对应审计
    content_id: Mapped[str] = mapped_column(String(36), nullable=False)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(8), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_text: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_kind: Mapped[str | None] = mapped_column(String(32), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    excerpt: Mapped[str] = mapped_column(String(220), default="", nullable=False)


class CommunityPost(TimestampMixin, Base):
    __tablename__ = "community_posts"
    __table_args__ = (
        Index("ix_community_posts_status_created", "status", "created_at"),
        Index("ix_community_posts_user", "user_id"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    # PUBLISHED / PENDING / REMOVED
    status: Mapped[str] = mapped_column(String(16), default="PUBLISHED", nullable=False)
    reply_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class CommunityPostLike(TimestampMixin, Base):
    """帖子点赞：一人一帖最多一条记录。

    唯一约束是并发幂等的最终保障：重复点赞不会产生第二行，
    也不会把 `community_posts.like_count` 多加一次。
    """

    __tablename__ = "community_post_likes"
    __table_args__ = (
        UniqueConstraint("post_id", "user_id", name="uq_community_post_likes_post_user"),
        Index("ix_community_post_likes_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    post_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )


class CommunityComment(TimestampMixin, Base):
    __tablename__ = "community_comments"
    __table_args__ = (
        Index("ix_community_comments_post_created", "post_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    post_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="PUBLISHED", nullable=False)


class CommunityCommentLike(TimestampMixin, Base):
    """评论点赞：一人一条评论最多一条记录。

    与帖子点赞一致，唯一约束是并发幂等的最终保障；评论点赞数不冗余存储，
    由 `community_comment_likes` 实时聚合（单篇帖子的评论量有限，一次分组查询即可）。
    """

    __tablename__ = "community_comment_likes"
    __table_args__ = (
        UniqueConstraint(
            "comment_id", "user_id", name="uq_community_comment_likes_comment_user"
        ),
        Index("ix_community_comment_likes_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    comment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("community_comments.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )


__all__ = [
    "KNOWLEDGE_CATEGORIES",
    "KNOWLEDGE_STATUSES",
    "MODERATION_CONTENT_TYPES",
    "MODERATION_DECISIONS",
    "AgentKnowledgeEntry",
    "CommunityComment",
    "CommunityCommentLike",
    "CommunityPost",
    "CommunityPostLike",
    "ModerationRecord",
]
