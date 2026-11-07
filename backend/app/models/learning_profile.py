"""岗位-技能映射与学习方向缺口反馈。

设计口径：
- 映射存库、后台可维护，代码与前端不写死岗位词；
- `role_key` 为稳定业务键，重复导入按它幂等，不覆盖后台已维护的映射；
- 缺口反馈只记录「用户想要的岗位词 + 映射到的方向 + 命中状态」，不做自动训练或聚类。
"""

from __future__ import annotations

import uuid

from sqlalchemy import JSON, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

JOB_PROFILE_STATUSES = ("ACTIVE", "DISABLED")
DEMAND_DIRECTION_STATUSES = ("MATCHED", "RESOURCE_PENDING", "UNMATCHED")
DEMAND_SOURCES = ("STUDY_PLAN", "RECOMMENDATION", "RESOURCE_REQUEST")
DEMAND_REQUEST_STATUSES = ("PENDING", "RESOLVED", "IGNORED")


class JobSkillProfile(TimestampMixin, Base):
    __tablename__ = "job_skill_profiles"
    __table_args__ = (
        Index("ix_job_skill_profiles_status_weight", "status", "sort_weight"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # 稳定业务键：导入脚本按它幂等，接口也用它定位
    role_key: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    role_name: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    aliases: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    fallback_tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default="ACTIVE", index=True, nullable=False
    )
    sort_weight: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class LearningDemandFeedback(TimestampMixin, Base):
    __tablename__ = "learning_demand_feedback"
    __table_args__ = (
        Index("ix_learning_demand_role_created", "role_key", "created_at"),
        Index("ix_learning_demand_user_created", "user_id", "created_at"),
        Index("ix_learning_demand_source_status", "source", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # 用户输入的岗位词（保留原样，便于运营看出实际说法）
    target_job_title: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    role_key: Mapped[str | None] = mapped_column(String(32), nullable=True)
    role_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    direction_status: Mapped[str] = mapped_column(String(16), nullable=False)
    detected_skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    source: Mapped[str] = mapped_column(
        String(16), default="STUDY_PLAN", nullable=False
    )
    # 资料需求反馈的补充说明与运营处理状态；学习规划自动写入时保持为空/PENDING
    note: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default="PENDING", nullable=False
    )


__all__ = [
    "DEMAND_DIRECTION_STATUSES",
    "DEMAND_REQUEST_STATUSES",
    "DEMAND_SOURCES",
    "JOB_PROFILE_STATUSES",
    "JobSkillProfile",
    "LearningDemandFeedback",
]
