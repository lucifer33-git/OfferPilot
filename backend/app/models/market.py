"""岗位市场聚合表：看板与列表的「样本量 / 采集时间 / 来源」口径。

数据由外部采集链路（`backend/data/jobs/`）写入或由导入脚本落库；
本表只做只读聚合，不在请求内做全量扫描。

可移植性：
- 维度字段用空串表示「全国/不限」，避免 NULL 参与唯一键导致 MySQL 与 SQLite 语义差异；
- `stat_date` 用 DATE，时间用 UTC naive DATETIME，与项目统一口径一致。
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class JobMarketStat(TimestampMixin, Base):
    __tablename__ = "job_market_stats"
    __table_args__ = (
        UniqueConstraint(
            "stat_date",
            "dimension",
            "dimension_value",
            name="uq_market_stats_dimension",
        ),
        Index("ix_market_stats_date_city", "stat_date", "city"),
        Index("ix_market_stats_date_dimension", "stat_date", "dimension"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    stat_date: Mapped[date] = mapped_column(Date, nullable=False)
    # 维度：CITY / JOB_TYPE / IDENTITY / MAJOR / EDUCATION / SKILL
    dimension: Mapped[str] = mapped_column(
        String(16), default="CITY", nullable=False
    )
    # 维度取值；CITY 行同时保留 city 列，兼容旧数据与索引
    dimension_value: Mapped[str] = mapped_column(
        String(64), default="", nullable=False
    )
    # 空串 = 全国 / 不限，避免 NULL 在唯一键中的差异
    city: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    industry_code: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    education_required: Mapped[str] = mapped_column(
        String(16), default="", nullable=False
    )

    job_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    median_salary: Mapped[int | None] = mapped_column(Integer, nullable=True)
    top_skills: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)

    # 数据来源：采集器名称 / 数据集版本，前端直接展示给用户
    source: Mapped[str] = mapped_column(String(64), default="dataset", nullable=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


__all__ = ["JobMarketStat"]
