"""平台级 AI 算力配置（超管维护的学校网关）。

设计要点：
- 与用户 BYOK 表 `user_ai_configs` 分开，避免作用域字段污染现有查询与索引；
- `api_key_cipher` 只存 Fernet 密文，`key_hint` 只存后四位用于展示；
- 用量按「用户 + 自然日（UTC）」落行，既支持全局预算统计，也支持按用户 Top N；
- 审计只记录「改动过哪些字段名」，永不记录密钥值。
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

PLATFORM_AI_STATUSES = ("ACTIVE", "DISABLED")
PLATFORM_AI_SCOPE = "GLOBAL"


class PlatformAIConfig(TimestampMixin, Base):
    """平台 key 配置：单行表，`scope` 唯一约束保证只有一份全局配置。"""

    __tablename__ = "platform_ai_configs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    scope: Mapped[str] = mapped_column(
        String(16), unique=True, nullable=False, default=PLATFORM_AI_SCOPE
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    base_url: Mapped[str] = mapped_column(String(255), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    api_key_cipher: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_hint: Mapped[str | None] = mapped_column(String(8), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)
    # 最近一次变更的操作人（用户 id + 脱敏学号快照，账号删除后仍可追溯）
    updated_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_student_id: Mapped[str | None] = mapped_column(String(32), nullable=True)


class PlatformAIUsage(TimestampMixin, Base):
    """平台算力用量：按用户与 UTC 自然日聚合，供预算熔断与 Top N 使用。"""

    __tablename__ = "platform_ai_usage"
    __table_args__ = (
        UniqueConstraint("user_id", "usage_date", name="uq_platform_ai_usage_user_date"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    usage_date: Mapped[date] = mapped_column(Date, nullable=False)
    call_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class PlatformAIConfigAudit(TimestampMixin, Base):
    """平台 AI 配置变更审计：只落字段名，不落密钥值。"""

    __tablename__ = "platform_ai_config_audits"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # 脱敏后的操作人学号（PII 不落原文）
    actor_student_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(16), default="UPDATE", nullable=False)
    # JSON 数组字符串，例如 ["base_url","model_name","api_key"]
    changed_fields: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)


__all__ = [
    "PLATFORM_AI_SCOPE",
    "PLATFORM_AI_STATUSES",
    "PlatformAIConfig",
    "PlatformAIConfigAudit",
    "PlatformAIUsage",
]
