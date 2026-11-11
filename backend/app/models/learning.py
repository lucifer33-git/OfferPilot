"""学习资源库：资源主表 + 后台变更审计。

设计口径：
- `data/learning/` 的 markdown 只是首次种子；导入后以库为准，后台可编辑；
- 公开接口只读 `PUBLISHED`，`DRAFT` / `ARCHIVED` 对外统一不可见；
- 分类按方向划分：求职方向「计算机类 / 金融财会类」，公共课方向
  「英语语法 / 高等数学 / 线性代数 / 概率论与数理统计」；
- 岗位-技能映射仍只覆盖两类求职方向（`JOB_PROFILE_CATEGORIES`），公共课不参与匹配；
- URL 参考导入保存清洗后的 markdown，绝不存原始 HTML。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

# 分类枚举：接口与导入脚本共用；长度需控制在表字段 String(24) 以内
CATEGORY_COMPUTER = "COMPUTER"
CATEGORY_FINANCE_ACCOUNTING = "FINANCE_ACCOUNTING"
# 公共课方向（2026-11 新增）：英语语法与三门数学公共课
CATEGORY_ENGLISH_GRAMMAR = "ENGLISH_GRAMMAR"
CATEGORY_MATH_CALCULUS = "MATH_CALCULUS"
CATEGORY_MATH_LINEAR_ALGEBRA = "MATH_LINEAR_ALGEBRA"
CATEGORY_MATH_PROB_STATS = "MATH_PROB_STATS"
LEARNING_CATEGORIES = (
    CATEGORY_COMPUTER,
    CATEGORY_FINANCE_ACCOUNTING,
    CATEGORY_ENGLISH_GRAMMAR,
    CATEGORY_MATH_CALCULUS,
    CATEGORY_MATH_LINEAR_ALGEBRA,
    CATEGORY_MATH_PROB_STATS,
)
# 岗位-技能映射表（job_skill_profiles）只服务求职方向，不接受公共课分类
JOB_PROFILE_CATEGORIES = (CATEGORY_COMPUTER, CATEGORY_FINANCE_ACCOUNTING)

LEARNING_STATUSES = ("DRAFT", "PUBLISHED", "ARCHIVED")
LEARNING_DIFFICULTIES = ("BEGINNER", "INTERMEDIATE", "ADVANCED")
LEARNING_SOURCE_TYPES = ("SEED", "URL_IMPORT", "MANUAL")
LEARNING_AUDIT_ACTIONS = (
    "CREATE",
    "UPDATE",
    "PUBLISH",
    "UNPUBLISH",
    "ARCHIVE",
    "SORT",
    "IMPORT",
    "URL_IMPORT",
)


class LearningResource(TimestampMixin, Base):
    __tablename__ = "learning_resources"
    __table_args__ = (
        Index("ix_learning_resources_status_weight", "status", "sort_weight"),
        Index("ix_learning_resources_category_status", "category", "status"),
        Index("ix_learning_resources_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # 稳定业务键：种子 / 后台 / 公开接口统一使用它作为资源 id
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    summary: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    audience: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    difficulty: Mapped[str] = mapped_column(
        String(16), default="BEGINNER", nullable=False
    )
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    body_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)

    status: Mapped[str] = mapped_column(
        String(16), default="DRAFT", index=True, nullable=False
    )
    sort_weight: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    source_type: Mapped[str] = mapped_column(
        String(16), default="SEED", nullable=False
    )
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    original_title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class LearningResourceAudit(TimestampMixin, Base):
    __tablename__ = "learning_resource_audits"
    __table_args__ = (
        Index("ix_learning_audits_resource_created", "resource_id", "created_at"),
        Index("ix_learning_audits_actor_created", "actor_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # 资源归档后仍可追溯；资源被物理删除时保留审计
    resource_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("learning_resources.id", ondelete="SET NULL"), nullable=True
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    changed_fields: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary: Mapped[str] = mapped_column(String(300), default="", nullable=False)


__all__ = [
    "CATEGORY_COMPUTER",
    "CATEGORY_ENGLISH_GRAMMAR",
    "CATEGORY_FINANCE_ACCOUNTING",
    "CATEGORY_MATH_CALCULUS",
    "CATEGORY_MATH_LINEAR_ALGEBRA",
    "CATEGORY_MATH_PROB_STATS",
    "JOB_PROFILE_CATEGORIES",
    "LEARNING_AUDIT_ACTIONS",
    "LEARNING_CATEGORIES",
    "LEARNING_DIFFICULTIES",
    "LEARNING_SOURCE_TYPES",
    "LEARNING_STATUSES",
    "LearningResource",
    "LearningResourceAudit",
]
