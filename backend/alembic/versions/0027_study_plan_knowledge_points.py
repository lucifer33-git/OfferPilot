"""学习规划任务改为知识点结构。

Revision ID: 0027_study_plan_knowledge_points
Revises: 0026_platform_ai
Create Date: 2026-11-11

说明：
- 新增 category / summary / key_points / exercises / source_hint 五列；
- MySQL 8 禁止 TEXT / JSON 列使用字面量 DEFAULT（ERROR 1101），因此除
  `category`（VARCHAR）外都建成可空列，迁移后统一回填；应用层继续用
  `description` 兜底读取历史行（见 `app/services/study_plan.py#_task_dict`）；
- 升级前先按 inspector 判断列是否存在，重跑不会因 `Duplicate column name` 失败。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0027_study_plan_knowledge_points"
down_revision = "0026_platform_ai"
branch_labels = None
depends_on = None

TABLE = "study_plan_tasks"


def _existing_columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {column["name"] for column in inspector.get_columns(TABLE)}


def upgrade() -> None:
    existing = _existing_columns()

    # VARCHAR 允许字面量默认值，保留 NOT NULL；其余三列建可空后回填
    if "category" not in existing:
        op.add_column(
            TABLE,
            sa.Column(
                "category",
                sa.String(length=16),
                nullable=False,
                server_default="concept",
            ),
        )
    if "summary" not in existing:
        op.add_column(TABLE, sa.Column("summary", sa.Text(), nullable=True))
    if "key_points" not in existing:
        op.add_column(TABLE, sa.Column("key_points", sa.JSON(), nullable=True))
    if "exercises" not in existing:
        op.add_column(TABLE, sa.Column("exercises", sa.JSON(), nullable=True))
    if "source_hint" not in existing:
        op.add_column(TABLE, sa.Column("source_hint", sa.String(length=160), nullable=True))

    # 回填历史行；JSON 列在 MySQL 上按合法 JSON 文本赋值，SQLite 下为 TEXT
    op.execute(sa.text(f"UPDATE {TABLE} SET summary = '' WHERE summary IS NULL"))
    op.execute(sa.text(f"UPDATE {TABLE} SET key_points = '[]' WHERE key_points IS NULL"))
    op.execute(sa.text(f"UPDATE {TABLE} SET exercises = '[]' WHERE exercises IS NULL"))


def downgrade() -> None:
    existing = _existing_columns()
    for name in ("source_hint", "exercises", "key_points", "summary", "category"):
        if name in existing:
            op.drop_column(TABLE, name)
