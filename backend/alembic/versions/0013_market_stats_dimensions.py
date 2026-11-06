"""岗位市场聚合扩展为多维统计（城市 / 岗位类型 / 身份 / 专业 / 学历 / 技能）。

Revision ID: 0013_market_stats_dimensions
Revises: 0012_session_replaced_by_unique
Create Date: 2026-11-06
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0013_market_stats_dimensions"
down_revision = "0012_session_replaced_by_unique"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("job_market_stats") as batch_op:
        batch_op.add_column(
            sa.Column("dimension", sa.String(length=16), nullable=False, server_default="CITY")
        )
        batch_op.add_column(
            sa.Column("dimension_value", sa.String(length=64), nullable=False, server_default="")
        )
    # 存量行都是城市维度：dimension_value 用原 city 回填
    op.execute(
        "UPDATE job_market_stats SET dimension = 'CITY', dimension_value = city "
        "WHERE dimension_value = ''"
    )
    with op.batch_alter_table("job_market_stats") as batch_op:
        batch_op.drop_constraint("uq_market_stats_dimension", type_="unique")
        batch_op.create_unique_constraint(
            "uq_market_stats_dimension", ["stat_date", "dimension", "dimension_value"]
        )
        batch_op.create_index(
            "ix_market_stats_date_dimension", ["stat_date", "dimension"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("job_market_stats") as batch_op:
        batch_op.drop_index("ix_market_stats_date_dimension")
        batch_op.drop_constraint("uq_market_stats_dimension", type_="unique")
        batch_op.create_unique_constraint(
            "uq_market_stats_dimension",
            ["stat_date", "city", "industry_code", "education_required"],
        )
        batch_op.drop_column("dimension_value")
        batch_op.drop_column("dimension")
