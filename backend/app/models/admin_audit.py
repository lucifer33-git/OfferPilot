"""管理员角色变更审计：操作人、目标、前后角色、学校、来源 IP、时间。"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

AUDIT_ACTIONS = ("GRANT", "CHANGE", "REVOKE")


class AdminRoleAudit(TimestampMixin, Base):
    __tablename__ = "admin_role_audits"
    __table_args__ = (
        Index("ix_admin_role_audits_target_created", "target_user_id", "created_at"),
        Index("ix_admin_role_audits_actor_created", "actor_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # 操作人；账号删除后置空，审计记录本身保留
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    target_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    old_role: Mapped[str | None] = mapped_column(String(16), nullable=True)
    new_role: Mapped[str | None] = mapped_column(String(16), nullable=True)
    school_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # 仅记录来源 IP（含端口前的主机地址），不记录完整请求头
    source_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)


__all__ = ["AUDIT_ACTIONS", "AdminRoleAudit"]
