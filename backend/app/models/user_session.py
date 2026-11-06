"""登录会话：承载刷新令牌的轮换、复用检测与撤销。

一条记录对应一次登录；刷新时旧记录标记 `rotated_at` / `replaced_by`，新记录接续。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # 刷新令牌的 jti（旧记录在轮换后保留，用于复用检测）
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    # 与该会话配套下发的 access 令牌 jti，保证宽限期内可重新生成同一组令牌，
    # 同时作为 access 令牌的撤销依据（无需独立黑名单表）
    access_jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # 后继会话的 jti；唯一约束保证一个旧会话最多接续一条新链（并发刷新兜底）
    replaced_by: Mapped[str | None] = mapped_column(
        String(64), nullable=True, unique=True, index=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
