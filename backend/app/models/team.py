"""团队招募申请表（公开提交、管理员处理，不提供公开查询）。"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

TEAM_APPLICATION_STATUSES = ("PENDING", "CONTACTED", "REJECTED")


class TeamApplication(TimestampMixin, Base):
    __tablename__ = "team_applications"
    __table_args__ = (
        Index("ix_team_applications_status_created", "status", "created_at"),
        Index("ix_team_applications_contact_created", "contact", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    # 学号或院系：两者都接受，由申请人填写，不做强校验
    student_id_or_department: Mapped[str] = mapped_column(String(120), nullable=False)
    # 意向角色（多选），JSON 字符串数组
    roles: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    skills_experience: Mapped[str] = mapped_column(Text, nullable=False)
    weekly_hours: Mapped[str] = mapped_column(String(32), nullable=False)
    contact: Mapped[str] = mapped_column(String(120), nullable=False)
    portfolio_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    extra_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # PENDING / CONTACTED / REJECTED
    status: Mapped[str] = mapped_column(
        String(16), default="PENDING", server_default="PENDING", nullable=False
    )
    handled_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    handled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


__all__ = ["TEAM_APPLICATION_STATUSES", "TeamApplication"]
