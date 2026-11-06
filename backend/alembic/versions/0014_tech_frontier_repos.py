"""技术前沿动态：GitHub 公开仓库快照表。

Revision ID: 0014_tech_frontier_repos
Revises: 0013_market_stats_dimensions
Create Date: 2026-11-06

说明：
- 数据由 `scripts/import_tech_frontier.py`（离线固定快照）或
  `scripts/refresh_tech_frontier.py`（一次性真实刷新）写入，应用只读；
- `repo_id` 为 GitHub 仓库数字 id，唯一约束保证幂等导入；
- 时间统一 UTC naive DATETIME。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_tech_frontier_repos"
down_revision: str | None = "0013_market_stats_dimensions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tech_frontier_repos",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("repo_id", sa.BigInteger(), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("owner", sa.String(length=100), nullable=False),
        sa.Column("primary_language", sa.String(length=64), nullable=True),
        sa.Column("stars", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("topics", sa.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("repo_created_at", sa.DateTime(), nullable=True),
        sa.Column("pushed_at", sa.DateTime(), nullable=True),
        sa.Column("collected_at", sa.DateTime(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="github"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("repo_id", name="uq_tech_frontier_repo_id"),
    )
    op.create_index(
        "ix_tech_frontier_language",
        "tech_frontier_repos",
        ["primary_language"],
        unique=False,
    )
    op.create_index(
        "ix_tech_frontier_stars", "tech_frontier_repos", ["stars"], unique=False
    )
    op.create_index(
        "ix_tech_frontier_pushed_at", "tech_frontier_repos", ["pushed_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_tech_frontier_pushed_at", table_name="tech_frontier_repos")
    op.drop_index("ix_tech_frontier_stars", table_name="tech_frontier_repos")
    op.drop_index("ix_tech_frontier_language", table_name="tech_frontier_repos")
    op.drop_table("tech_frontier_repos")
