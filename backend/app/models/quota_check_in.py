"""每日签到领取简历额度的历史记录。

设计口径：
- 一个用户每个 `Asia/Shanghai` 自然日最多一条记录，由唯一约束兜底；
- 记录本次签到前后的额度与实发额度，便于追溯「这 3 次是哪次签到给的」；
- 连续签到的未来需求直接基于 `check_in_date` 计算，无需额外字段。
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class QuotaCheckIn(TimestampMixin, Base):
    __tablename__ = "quota_check_ins"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "check_in_date", name="uq_quota_check_ins_user_date"
        ),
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
    # 以 Asia/Shanghai 自然日为准，不是 UTC 日期
    check_in_date: Mapped[date] = mapped_column(Date, nullable=False)
    quota_before: Mapped[int] = mapped_column(Integer, nullable=False)
    quota_granted: Mapped[int] = mapped_column(Integer, nullable=False)
    quota_after: Mapped[int] = mapped_column(Integer, nullable=False)
