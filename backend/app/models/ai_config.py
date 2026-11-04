"""用户级 AI 模型配置（BYOK）。

- `api_key_cipher` 存 Fernet 密文；`key_hint` 只存后四位用于展示；
- 使用统计按自然日重置，字段留在本表避免再开一张流水表（MVP 口径）；
- 不记录任何明文密钥 / 上游响应体。
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

AI_PROVIDERS = ("openai-compatible", "deepseek", "dashscope", "ollama")
AI_CONFIG_STATUSES = ("ACTIVE", "INVALID", "DISABLED")


class UserAIConfig(TimestampMixin, Base):
    __tablename__ = "user_ai_configs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), unique=True, index=True, nullable=False
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    base_url: Mapped[str] = mapped_column(String(255), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    api_key_cipher: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_hint: Mapped[str | None] = mapped_column(String(8), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), default="ACTIVE", nullable=False
    )

    # 累计与当日用量（按 UTC 自然日重置；跨库只用普通字段与原子 UPDATE）
    call_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    daily_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


__all__ = ["AI_CONFIG_STATUSES", "AI_PROVIDERS", "UserAIConfig"]
