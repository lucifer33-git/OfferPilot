"""用户额度字段（MVP：简单计数）。

Revision ID: 0004_entitlement
Revises: 0003_reports
Create Date: 2026-11-04

口径：
- 只做 `entitlement_type` + `quota_remaining` 计数，不做积分流水 / 充值 / 套餐；
- 扣减必须使用原子 UPDATE（`quota_remaining = quota_remaining - 1 AND quota_remaining > 0`），
  禁止在应用层读-改-写；
- `UNLIMITED` 与演示账号不扣减。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_entitlement"
down_revision: str | None = "0003_reports"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "entitlement_type",
            sa.String(length=16),
            nullable=False,
            server_default="STANDARD",
        ),
    )
    op.add_column("users", sa.Column("quota_remaining", sa.Integer(), nullable=True))
    # 迁移前已存在的用户按默认额度补齐；演示账号由种子脚本改为 UNLIMITED
    op.execute("UPDATE users SET quota_remaining = 10 WHERE quota_remaining IS NULL")


def downgrade() -> None:
    op.drop_column("users", "quota_remaining")
    op.drop_column("users", "entitlement_type")
