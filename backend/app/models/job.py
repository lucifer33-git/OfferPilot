"""岗位池与岗位 × 技能 / 专业关系。

关键取舍：
- 技能、专业必须走中间表，前端要按它们反查岗位，JSON 数组无法有效索引；
- `company_name` 冗余一份，列表页不 JOIN companies；
- `dedup_hash` 唯一，跨来源重复岗位靠数据库兜底。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

JOB_STATUSES = ("PUBLISHED", "OFFLINE")
EDUCATION_REQUIRED = ("ASSOCIATE", "BACHELOR", "MASTER", "DOCTOR", "UNLIMITED")


class Job(TimestampMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_status_published", "status", "published_at"),
        Index("ix_jobs_city_status_published", "city", "status", "published_at"),
        Index("ix_jobs_industry_status", "industry_code", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    company_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("companies.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    # 列表页展示用冗余；企业改名后需回填（TODO：由数据同步任务处理）
    company_name: Mapped[str] = mapped_column(String(128), nullable=False)

    title: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    industry_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    city: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    # 数据集常缺薪资：允许 NULL，接口返回 null，不臆造 0
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    education_required: Mapped[str] = mapped_column(
        String(16), default="UNLIMITED", nullable=False
    )
    headcount: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    hired_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    applicants_30d: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    requirements: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="seed", nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default="PUBLISHED", index=True, nullable=False
    )
    dedup_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class JobSkill(Base):
    __tablename__ = "job_skills"
    __table_args__ = (
        Index("ix_job_skills_skill_job", "skill_code", "job_id"),
    )

    job_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    skill_code: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("dim_skill.code", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    required_level: Mapped[str] = mapped_column(
        String(16), default="INTERMEDIATE", nullable=False
    )


class JobMajor(Base):
    __tablename__ = "job_majors"
    __table_args__ = (Index("ix_job_majors_major_job", "major_code", "job_id"),)

    job_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    major_code: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("dim_major.code", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    # 权重：核心对口专业 vs 可接受专业，匹配打分用（TODO：口径待产品确认）
    weight: Mapped[int] = mapped_column(Integer, default=100, nullable=False)


__all__ = [
    "EDUCATION_REQUIRED",
    "JOB_STATUSES",
    "Job",
    "JobMajor",
    "JobSkill",
]
