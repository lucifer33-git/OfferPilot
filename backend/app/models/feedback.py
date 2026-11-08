"""用户反馈：功能建议 / 问题反馈 / 内容纠错 / 其他。

口径：
- 登录用户与游客都可提交；游客不落 `user_id`，因此也无法按学校归属；
- `school_code` 在提交时从用户冗余落库，后台按学校隔离时无需再关联 users；
- 状态机 `NEW → PROCESSING → RESOLVED / CLOSED`。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

FEEDBACK_TYPES = (
    "FEATURE_SUGGESTION",
    "PROBLEM_REPORT",
    "CONTENT_CORRECTION",
    "OTHER",
)
FEEDBACK_STATUSES = ("NEW", "PROCESSING", "RESOLVED", "CLOSED")


class UserFeedback(TimestampMixin, Base):
    __tablename__ = "user_feedback"
    __table_args__ = (
        Index("ix_user_feedback_status_created", "status", "created_at"),
        Index("ix_user_feedback_school_created", "school_code", "created_at"),
        Index("ix_user_feedback_contact_created", "contact", "created_at"),
        Index("ix_user_feedback_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    school_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # FEATURE_SUGGESTION / PROBLEM_REPORT / CONTENT_CORRECTION / OTHER
    type: Mapped[str] = mapped_column(String(24), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # 可选联系方式（手机/邮箱/微信等），用于运营回访；不做格式强校验
    contact: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # 可选页面路径，如 /dashboard
    page_path: Mapped[str | None] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), default="NEW", server_default="NEW", nullable=False
    )
    handled_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    handled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


__all__ = ["FEEDBACK_STATUSES", "FEEDBACK_TYPES", "UserFeedback"]
