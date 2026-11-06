"""学习资源库 + 用户权限角色。

Revision ID: 0016_learning_resources
Revises: 0015_agent_knowledge_community
Create Date: 2026-11-06

说明：
- `users.role` 新增列（USER/ADMIN），默认 USER；`status` 保持账号生命周期语义不变；
  SQLite 通过 ADD COLUMN + server_default 完成，老账号自动为 USER。
- `learning_resources` 的 `slug` 唯一，导入脚本按它幂等 upsert；
- 公开接口只读 PUBLISHED；审计表在资源归档后仍保留。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0016_learning_resources"
down_revision = "0015_agent_knowledge_community"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=16), nullable=False, server_default="USER"),
    )
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    op.create_table(
        "learning_resources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("summary", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("audience", sa.JSON(), nullable=False),
        sa.Column(
            "difficulty", sa.String(length=16), nullable=False, server_default="BEGINNER"
        ),
        sa.Column(
            "estimated_minutes", sa.Integer(), nullable=False, server_default="30"
        ),
        sa.Column("body_markdown", sa.Text(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), nullable=False, server_default="DRAFT"
        ),
        sa.Column("sort_weight", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "source_type", sa.String(length=16), nullable=False, server_default="SEED"
        ),
        sa.Column("source_url", sa.String(length=512), nullable=True),
        sa.Column("fetched_at", sa.DateTime(), nullable=True),
        sa.Column("original_title", sa.String(length=300), nullable=True),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_learning_resources_slug"),
    )
    op.create_index(
        "ix_learning_resources_slug", "learning_resources", ["slug"], unique=True
    )
    op.create_index(
        "ix_learning_resources_category", "learning_resources", ["category"]
    )
    op.create_index("ix_learning_resources_status", "learning_resources", ["status"])
    op.create_index(
        "ix_learning_resources_status_weight",
        "learning_resources",
        ["status", "sort_weight"],
    )
    op.create_index(
        "ix_learning_resources_category_status",
        "learning_resources",
        ["category", "status"],
    )
    op.create_index("ix_learning_resources_created", "learning_resources", ["created_at"])

    op.create_table(
        "learning_resource_audits",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("resource_id", sa.String(length=36), nullable=True),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("changed_fields", sa.JSON(), nullable=False),
        sa.Column("summary", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["resource_id"], ["learning_resources.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_learning_audits_resource_created",
        "learning_resource_audits",
        ["resource_id", "created_at"],
    )
    op.create_index(
        "ix_learning_audits_actor_created",
        "learning_resource_audits",
        ["actor_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_learning_audits_actor_created", table_name="learning_resource_audits"
    )
    op.drop_index(
        "ix_learning_audits_resource_created", table_name="learning_resource_audits"
    )
    op.drop_table("learning_resource_audits")

    op.drop_index("ix_learning_resources_created", table_name="learning_resources")
    op.drop_index(
        "ix_learning_resources_category_status", table_name="learning_resources"
    )
    op.drop_index(
        "ix_learning_resources_status_weight", table_name="learning_resources"
    )
    op.drop_index("ix_learning_resources_status", table_name="learning_resources")
    op.drop_index("ix_learning_resources_category", table_name="learning_resources")
    op.drop_index("ix_learning_resources_slug", table_name="learning_resources")
    op.drop_table("learning_resources")

    op.drop_index("ix_users_role", table_name="users")
    op.drop_column("users", "role")
