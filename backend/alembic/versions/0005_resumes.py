"""简历任务与产物（LaTeX PDF + .tex）。

Revision ID: 0005_resumes
Revises: 0004_entitlement
Create Date: 2026-11-04
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_resumes"
down_revision: str | None = "0004_entitlement"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "resume_tasks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=64), nullable=False),
        sa.Column("template", sa.String(length=32), nullable=False),
        sa.Column("target_job_id", sa.String(length=36), nullable=True),
        sa.Column("error", sa.JSON(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_job_id"], ["jobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "idempotency_key", name="uq_resume_tasks_user_idempotency"
        ),
    )
    op.create_index(
        "ix_resume_tasks_user_created", "resume_tasks", ["user_id", "created_at"], unique=False
    )
    op.create_index("ix_resume_tasks_status", "resume_tasks", ["status"], unique=False)

    op.create_table(
        "resume_artifacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("task_id", sa.String(length=36), nullable=False),
        sa.Column("file_type", sa.String(length=8), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["resume_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", "file_type", name="uq_resume_artifacts_task_type"),
    )
    op.create_index("ix_resume_artifacts_task_id", "resume_artifacts", ["task_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_resume_artifacts_task_id", table_name="resume_artifacts")
    op.drop_table("resume_artifacts")
    op.drop_index("ix_resume_tasks_status", table_name="resume_tasks")
    op.drop_index("ix_resume_tasks_user_created", table_name="resume_tasks")
    op.drop_table("resume_tasks")
