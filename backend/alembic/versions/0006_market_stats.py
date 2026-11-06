"""岗位市场聚合表（看板/列表的样本量与采集时间口径）。

Revision ID: 0006_market_stats
Revises: 0005_resumes
Create Date: 2026-11-04

说明：
- 数据由外部采集链路（`backend/data/jobs/`）导入，应用只读；
- `city` / `industry_code` / `education_required` 用空串表示「全国/不限」，
  避免 NULL 在唯一键中的跨库差异；
- 时间统一 UTC naive DATETIME。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_market_stats"
down_revision: str | None = "0005_resumes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "job_market_stats",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("stat_date", sa.Date(), nullable=False),
        sa.Column("city", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("industry_code", sa.String(length=32), nullable=False, server_default=""),
        sa.Column(
            "education_required", sa.String(length=16), nullable=False, server_default=""
        ),
        sa.Column("job_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sample_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("avg_salary_min", sa.Integer(), nullable=True),
        sa.Column("avg_salary_max", sa.Integer(), nullable=True),
        sa.Column("median_salary", sa.Integer(), nullable=True),
        sa.Column("top_skills", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False, server_default="dataset"),
        sa.Column("collected_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "stat_date",
            "city",
            "industry_code",
            "education_required",
            name="uq_market_stats_dimension",
        ),
    )
    op.create_index(
        "ix_market_stats_date_city", "job_market_stats", ["stat_date", "city"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_market_stats_date_city", table_name="job_market_stats")
    op.drop_table("job_market_stats")
