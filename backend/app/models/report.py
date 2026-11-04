"""求职报告与生成时冻结的数据快照。

- 报告正文放 JSON（整份读取，不拆 `report_sections`）；
- 每次生成冻结一份 `data_snapshots.payload`，保证数字可复现；
- 过期后只清正文、保留摘要行（清理任务待 P2 实现，TODO）。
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

REPORT_STATUSES = ("PENDING", "RUNNING", "SUCCEEDED", "FAILED", "CANCELED")
REPORT_FOCUS = ("SKILL_GAP", "SALARY", "INTERVIEW", "LEARNING", "CITY")


class DataSnapshot(Base):
    """只追加写；`payload` 为生成时冻结的画像/岗位/口径。"""

    __tablename__ = "data_snapshots"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    schema_version: Mapped[str] = mapped_column(String(16), default="v1", nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class Report(TimestampMixin, Base):
    __tablename__ = "reports"
    __table_args__ = (
        Index("ix_reports_user_created", "user_id", "created_at"),
        Index("ix_reports_user_status_created", "user_id", "status", "created_at"),
        Index("ix_reports_expires_at", "expires_at"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_reports_user_idempotency"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(16), default="PENDING", index=True, nullable=False
    )
    target_job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    target_job_title: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    focus: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    content: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    match_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model: Mapped[str] = mapped_column(String(64), default="rule-based-skeleton", nullable=False)
    error: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    data_snapshot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("data_snapshots.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
