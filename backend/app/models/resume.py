"""简历生成任务与产物（LaTeX → PDF + .tex 源文件）。

MVP 口径：
- 任务与产物元数据入库，文件本身落对象存储；本地开发暂存 `storage/resumes/<task_id>/`，
  数据库只保存相对 object_key，不保存本地绝对路径或签名 URL；
- 任务化接口：创建 → 状态查询 → 产物下载；编译当前在创建请求内同步完成（TODO 异步化）；
- 不做版本对比 / 模板市场 / 在线编辑（后续阶段）。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

RESUME_TASK_STATUSES = ("QUEUED", "PROCESSING", "SUCCEEDED", "FAILED", "TIMEOUT")
RESUME_FILE_TYPES = ("PDF", "TEX")


class ResumeTask(TimestampMixin, Base):
    __tablename__ = "resume_tasks"
    __table_args__ = (
        Index("ix_resume_tasks_user_created", "user_id", "created_at"),
        UniqueConstraint(
            "user_id", "idempotency_key", name="uq_resume_tasks_user_idempotency"
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(16), default="QUEUED", index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(64), default="我的简历", nullable=False)
    template: Mapped[str] = mapped_column(String(32), default="classic", nullable=False)
    target_job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    error: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ResumeArtifact(Base):
    __tablename__ = "resume_artifacts"
    __table_args__ = (
        UniqueConstraint("task_id", "file_type", name="uq_resume_artifacts_task_type"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("resume_tasks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    file_type: Mapped[str] = mapped_column(String(8), nullable=False)
    # 对象存储相对键（COS key）；本地开发映射到 storage 目录，禁止存绝对路径
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


__all__ = ["RESUME_FILE_TYPES", "RESUME_TASK_STATUSES", "ResumeArtifact", "ResumeTask"]
