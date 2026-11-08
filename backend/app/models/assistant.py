"""站内 AI 助手：会话与消息。

设计取舍：
- 会话按用户隔离：`session_id` 由前端持有，服务层校验 `user_id` 归属，越权统一 404；
- 消息只存聊天原文、角色与模型标识，不存密钥、系统提示词或知识库全文；
- 表内不限条数，历史轮数在服务层裁剪（最近 10 轮）；
- 失败轮次不落库，前端可直接重试，避免把半截回答留在历史里。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

ASSISTANT_MESSAGE_ROLES = ("user", "assistant")


class AssistantSession(TimestampMixin, Base):
    __tablename__ = "assistant_sessions"
    __table_args__ = (
        Index("ix_assistant_sessions_user_updated", "user_id", "updated_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # 取首条用户消息前 40 字，仅用于前端会话标题展示
    title: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AssistantMessage(TimestampMixin, Base):
    __tablename__ = "assistant_messages"
    __table_args__ = (
        Index("ix_assistant_messages_session_created", "session_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assistant_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(12), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


__all__ = ["ASSISTANT_MESSAGE_ROLES", "AssistantMessage", "AssistantSession"]
