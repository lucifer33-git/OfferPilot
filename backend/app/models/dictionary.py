"""小型字典表。

设计取向（数据库设计思路 §1.2）：不做万能 `dim_term`，否则外键语义与校验会失控。
"""

from __future__ import annotations

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class DimIndustry(TimestampMixin, Base):
    __tablename__ = "dim_industry"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    parent_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class DimSkill(TimestampMixin, Base):
    __tablename__ = "dim_skill"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(32), nullable=True)


class DimMajor(TimestampMixin, Base):
    __tablename__ = "dim_major"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(32), nullable=True)
