"""数据库基础类与通用列。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.utils.context import utcnow


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    """审计列：所有表都必须带 created_at / updated_at（对齐 Product_Manager/roles/dbmsAG.md 约定）。"""

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )
