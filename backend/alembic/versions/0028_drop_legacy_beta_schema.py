"""移除公测期遗留表与字段。

Revision ID: 0028_drop_legacy_beta_schema
Revises: 0027_study_plan_knowledge_points
Create Date: 2026-12-08

说明：
- 学号 / 学校分组相关字段（users.student_id、users.school_code、
  student_profiles.school_code、user_feedback.school_code、
  admin_role_audits.school_code、moderation_actions.school_code）已无业务用途；
- 团队招募、平台 AI 算力相关表（team_applications、platform_ai_*）对应功能已下线；
- 全部操作先按 inspector 判断是否存在，重复执行不报错；
- SQLite 的 DROP COLUMN 通过 batch 模式执行。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0028_drop_legacy_beta_schema"
down_revision = "0027_study_plan_knowledge_points"
branch_labels = None
depends_on = None


def _inspector() -> sa.Inspector:
    return sa.inspect(op.get_bind())


def _table_exists(table: str) -> bool:
    return table in _inspector().get_table_names()


def _index_exists(table: str, index: str) -> bool:
    if not _table_exists(table):
        return False
    return index in {item["name"] for item in _inspector().get_indexes(table)}


def _column_exists(table: str, column: str) -> bool:
    if not _table_exists(table):
        return False
    return column in {item["name"] for item in _inspector().get_columns(table)}


def _drop_index(table: str, index: str) -> None:
    if _index_exists(table, index):
        op.drop_index(index, table_name=table)


def _drop_column(table: str, column: str) -> None:
    if _column_exists(table, column):
        with op.batch_alter_table(table) as batch:
            batch.drop_column(column)


def _drop_table(table: str) -> None:
    if _table_exists(table):
        op.drop_table(table)


def upgrade() -> None:
    # 平台级 AI 配置（可能含历史加密密钥）与用量、审计，整体下线
    _drop_table("platform_ai_config_audits")
    _drop_table("platform_ai_usage")
    _drop_table("platform_ai_configs")

    # 团队招募申请
    _drop_table("team_applications")

    # 学号与学校分组字段（先删索引，兼容 MySQL / SQLite）
    _drop_index("users", "ix_users_student_id")
    _drop_index("users", "ix_users_school_code")
    _drop_column("users", "student_id")
    _drop_column("users", "school_code")

    _drop_column("student_profiles", "school_code")

    _drop_index("user_feedback", "ix_user_feedback_school_created")
    _drop_column("user_feedback", "school_code")

    _drop_column("admin_role_audits", "school_code")

    _drop_index("moderation_actions", "ix_moderation_actions_school_created")
    _drop_column("moderation_actions", "school_code")


def downgrade() -> None:
    # 仅恢复结构，不恢复已丢弃的数据
    if not _column_exists("users", "student_id"):
        with op.batch_alter_table("users") as batch:
            batch.add_column(sa.Column("student_id", sa.String(length=32), nullable=True))
            batch.create_index("ix_users_student_id", ["student_id"], unique=True)
    if not _column_exists("users", "school_code"):
        with op.batch_alter_table("users") as batch:
            batch.add_column(sa.Column("school_code", sa.String(length=32), nullable=True))
            batch.create_index("ix_users_school_code", ["school_code"])

    if not _column_exists("student_profiles", "school_code"):
        with op.batch_alter_table("student_profiles") as batch:
            batch.add_column(sa.Column("school_code", sa.String(length=32), nullable=True))

    if not _column_exists("user_feedback", "school_code"):
        with op.batch_alter_table("user_feedback") as batch:
            batch.add_column(sa.Column("school_code", sa.String(length=32), nullable=True))
            batch.create_index(
                "ix_user_feedback_school_created", ["school_code", "created_at"]
            )

    if not _column_exists("admin_role_audits", "school_code"):
        with op.batch_alter_table("admin_role_audits") as batch:
            batch.add_column(sa.Column("school_code", sa.String(length=32), nullable=True))

    if not _column_exists("moderation_actions", "school_code"):
        with op.batch_alter_table("moderation_actions") as batch:
            batch.add_column(sa.Column("school_code", sa.String(length=32), nullable=True))
            batch.create_index(
                "ix_moderation_actions_school_created", ["school_code", "created_at"]
            )

    if not _table_exists("team_applications"):
        op.create_table(
            "team_applications",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("name", sa.String(length=64), nullable=False),
            sa.Column("student_id_or_department", sa.String(length=120), nullable=False),
            sa.Column("roles", sa.JSON(), nullable=False),
            sa.Column("skills_experience", sa.Text(), nullable=False),
            sa.Column("weekly_hours", sa.String(length=32), nullable=False),
            sa.Column("contact", sa.String(length=120), nullable=False),
            sa.Column("portfolio_url", sa.String(length=512), nullable=True),
            sa.Column("extra_notes", sa.Text(), nullable=False),
            sa.Column(
                "status", sa.String(length=16), nullable=False, server_default="PENDING"
            ),
            sa.Column("handled_by", sa.String(length=36), nullable=True),
            sa.Column("handled_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["handled_by"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_team_applications_status_created",
            "team_applications",
            ["status", "created_at"],
        )
        op.create_index(
            "ix_team_applications_contact_created",
            "team_applications",
            ["contact", "created_at"],
        )

    if not _table_exists("platform_ai_configs"):
        op.create_table(
            "platform_ai_configs",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("scope", sa.String(length=16), nullable=False),
            sa.Column("provider", sa.String(length=32), nullable=False),
            sa.Column("base_url", sa.String(length=255), nullable=False),
            sa.Column("model_name", sa.String(length=128), nullable=False),
            sa.Column("api_key_cipher", sa.Text(), nullable=True),
            sa.Column("key_hint", sa.String(length=8), nullable=True),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("updated_by", sa.String(length=36), nullable=True),
            sa.Column("updated_by_student_id", sa.String(length=32), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("scope", name="uq_platform_ai_configs_scope"),
        )

    if not _table_exists("platform_ai_usage"):
        op.create_table(
            "platform_ai_usage",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("usage_date", sa.Date(), nullable=False),
            sa.Column("call_count", sa.Integer(), nullable=False),
            sa.Column("token_count", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "user_id", "usage_date", name="uq_platform_ai_usage_user_date"
            ),
        )
        op.create_index("ix_platform_ai_usage_user_id", "platform_ai_usage", ["user_id"])
        op.create_index("ix_platform_ai_usage_date", "platform_ai_usage", ["usage_date"])

    if not _table_exists("platform_ai_config_audits"):
        op.create_table(
            "platform_ai_config_audits",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("actor_id", sa.String(length=36), nullable=True),
            sa.Column("actor_student_id", sa.String(length=32), nullable=True),
            sa.Column("action", sa.String(length=16), nullable=False),
            sa.Column("changed_fields", sa.Text(), nullable=False),
            sa.Column("source_ip", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_platform_ai_config_audits_created_at",
            "platform_ai_config_audits",
            ["created_at"],
        )
