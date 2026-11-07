"""岗位-技能映射 + 学习方向缺口反馈。

Revision ID: 0018_job_skill_profiles
Revises: 0017_team_applications
Create Date: 2026-11-07

说明：
- `job_skill_profiles.role_key` 唯一，导入脚本按它幂等；导入后以库为准，后台可改；
- `learning_demand_feedback` 只做运营反馈，不参与匹配；用户删除后保留记录（SET NULL）；
- 所有列都带长度，避免 MySQL utf8mb4 下索引超限。
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0018_job_skill_profiles"
down_revision = "0017_team_applications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "job_skill_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("role_key", sa.String(length=32), nullable=False),
        sa.Column("role_name", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("aliases", sa.JSON(), nullable=False),
        sa.Column("skills", sa.JSON(), nullable=False),
        sa.Column("fallback_tags", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column("sort_weight", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("role_key", name="uq_job_skill_profiles_role_key"),
    )
    op.create_index(
        "ix_job_skill_profiles_role_key", "job_skill_profiles", ["role_key"], unique=True
    )
    op.create_index(
        "ix_job_skill_profiles_status", "job_skill_profiles", ["status"]
    )
    op.create_index(
        "ix_job_skill_profiles_status_weight",
        "job_skill_profiles",
        ["status", "sort_weight"],
    )

    op.create_table(
        "learning_demand_feedback",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column(
            "target_job_title", sa.String(length=128), nullable=False, server_default=""
        ),
        sa.Column("role_key", sa.String(length=32), nullable=True),
        sa.Column("role_name", sa.String(length=64), nullable=True),
        sa.Column("direction_status", sa.String(length=16), nullable=False),
        sa.Column("detected_skills", sa.JSON(), nullable=False),
        sa.Column(
            "source", sa.String(length=16), nullable=False, server_default="STUDY_PLAN"
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_learning_demand_role_created",
        "learning_demand_feedback",
        ["role_key", "created_at"],
    )
    op.create_index(
        "ix_learning_demand_user_created",
        "learning_demand_feedback",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_learning_demand_user_created", table_name="learning_demand_feedback"
    )
    op.drop_index(
        "ix_learning_demand_role_created", table_name="learning_demand_feedback"
    )
    op.drop_table("learning_demand_feedback")

    op.drop_index(
        "ix_job_skill_profiles_status_weight", table_name="job_skill_profiles"
    )
    op.drop_index("ix_job_skill_profiles_status", table_name="job_skill_profiles")
    op.drop_index(
        "ix_job_skill_profiles_role_key", table_name="job_skill_profiles"
    )
    op.drop_table("job_skill_profiles")
