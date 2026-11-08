"""学校维度 + 三档角色 + 管理员审计 + 用户反馈。

Revision ID: 0020_school_roles_feedback
Revises: 0019_learning_resource_requests
Create Date: 2026-11-08

说明：
- `users.school_code` 新增并回填历史账号为 SUFE（老数据不丢）；
- 历史 `role=ADMIN` 统一转为 `SUPER_ADMIN`，可重复执行（幂等）；
- 新增 `admin_role_audits`（角色变更审计）与 `user_feedback`（用户反馈）；
- 列长度与索引均在 utf8mb4 限制内，SQLite / MySQL 均可执行。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0020_school_roles_feedback"
down_revision = "0019_learning_resource_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("school_code", sa.String(length=32), nullable=True))
        batch.create_index("ix_users_school_code", ["school_code"])

    # 历史账号归 SUFE；已有 school_code 的账号不覆盖
    op.execute(
        sa.text("UPDATE users SET school_code = 'SUFE' WHERE school_code IS NULL")
    )
    # 线上已存在的 ADMIN 统一收敛到三档枚举；重复执行无副作用
    op.execute(
        sa.text("UPDATE users SET role = 'SUPER_ADMIN' WHERE role = 'ADMIN'")
    )

    op.create_table(
        "admin_role_audits",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("actor_id", sa.String(length=36), nullable=True),
        sa.Column("target_user_id", sa.String(length=36), nullable=True),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("old_role", sa.String(length=16), nullable=True),
        sa.Column("new_role", sa.String(length=16), nullable=True),
        sa.Column("school_code", sa.String(length=32), nullable=True),
        sa.Column("source_ip", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_admin_role_audits_target_created",
        "admin_role_audits",
        ["target_user_id", "created_at"],
    )
    op.create_index(
        "ix_admin_role_audits_actor_created",
        "admin_role_audits",
        ["actor_id", "created_at"],
    )

    op.create_table(
        "user_feedback",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("school_code", sa.String(length=32), nullable=True),
        sa.Column("type", sa.String(length=24), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("contact", sa.String(length=120), nullable=True),
        sa.Column("page_path", sa.String(length=256), nullable=True),
        sa.Column(
            "status", sa.String(length=16), nullable=False, server_default="NEW"
        ),
        sa.Column("handled_by", sa.String(length=36), nullable=True),
        sa.Column("handled_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["handled_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_user_feedback_status_created",
        "user_feedback",
        ["status", "created_at"],
    )
    op.create_index(
        "ix_user_feedback_school_created",
        "user_feedback",
        ["school_code", "created_at"],
    )
    op.create_index(
        "ix_user_feedback_contact_created",
        "user_feedback",
        ["contact", "created_at"],
    )
    op.create_index(
        "ix_user_feedback_user_created",
        "user_feedback",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    for name in (
        "ix_user_feedback_user_created",
        "ix_user_feedback_contact_created",
        "ix_user_feedback_school_created",
        "ix_user_feedback_status_created",
    ):
        op.drop_index(name, table_name="user_feedback")
    op.drop_table("user_feedback")

    for name in (
        "ix_admin_role_audits_actor_created",
        "ix_admin_role_audits_target_created",
    ):
        op.drop_index(name, table_name="admin_role_audits")
    op.drop_table("admin_role_audits")

    # 回滚到旧枚举：三档管理员统一写回 ADMIN（仅用于本地/回滚演练）
    op.execute(
        sa.text(
            "UPDATE users SET role = 'ADMIN' "
            "WHERE role IN ('SUPER_ADMIN', 'SCHOOL_ADMIN')"
        )
    )
    with op.batch_alter_table("users") as batch:
        batch.drop_index("ix_users_school_code")
        batch.drop_column("school_code")
