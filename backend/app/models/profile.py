"""学生画像：主表与教育 / 项目 / 技能从属表。

口径（docs/planning/数据库设计思路-v0.1.md §1.1、§3）：
- 认证字段留在 `users`，画像含 PII 与可筛选字段，独立成表，一对一；
- 教育、项目、技能需要逐条增删改与匹配打分，因此独立成行，不塞进 JSON；
- 时间统一 UTC 存储，展示层转 +08:00。
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

GENDERS = ("MALE", "FEMALE", "UNDISCLOSED")
DEGREES = ("ASSOCIATE", "BACHELOR", "MASTER", "DOCTOR")
SKILL_LEVELS = ("BEGINNER", "INTERMEDIATE", "ADVANCED")


class StudentProfile(TimestampMixin, Base):
    """与 `users` 一对一；用户首次写画像时惰性创建。"""

    __tablename__ = "student_profiles"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    real_name: Mapped[str | None] = mapped_column(String(20), nullable=True)
    gender: Mapped[str | None] = mapped_column(String(16), nullable=True)
    school: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # 稳定学校标识（如 SUFE），用于额度与运营口径；不做学校校验
    school_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    major: Mapped[str | None] = mapped_column(String(64), nullable=True)
    degree: Mapped[str | None] = mapped_column(String(16), nullable=True)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    city: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # 只放展示型偏好，不参与筛选；筛选走 code 关联的字典/中间表
    target_industries: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    target_job_titles: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    profile_completeness: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Education(TimestampMixin, Base):
    __tablename__ = "educations"
    __table_args__ = (Index("ix_educations_user_start", "user_id", "start_date"),)

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    school: Mapped[str] = mapped_column(String(64), nullable=False)
    major: Mapped[str] = mapped_column(String(64), nullable=False)
    degree: Mapped[str] = mapped_column(String(16), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)


class ProjectExperience(TimestampMixin, Base):
    __tablename__ = "project_experiences"
    __table_args__ = (Index("ix_project_experiences_user_start", "user_id", "start_date"),)

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    tech_stack: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    highlights: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    link: Mapped[str | None] = mapped_column(String(512), nullable=True)


class UserSkill(TimestampMixin, Base):
    __tablename__ = "user_skills"
    __table_args__ = (
        UniqueConstraint("user_id", "skill_name", name="uq_user_skills_user_name"),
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
    # 若来自字典则回填 code；手填技能允许 code 为空
    skill_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    skill_name: Mapped[str] = mapped_column(String(64), nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False)
