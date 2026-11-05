"""岗位薪资允许为空（数据集常缺薪资，接口返回 null 而不是 0）。

Revision ID: 0011_job_salary_nullable
Revises: 0010_user_student_id
Create Date: 2026-11-05
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0011_job_salary_nullable"
down_revision = "0010_user_student_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("jobs") as batch_op:
        batch_op.alter_column("salary_min", existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("salary_max", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    # 若库中已有 NULL 薪资，回滚会失败；需先补值或清理数据。
    with op.batch_alter_table("jobs") as batch_op:
        batch_op.alter_column("salary_min", existing_type=sa.Integer(), nullable=False)
        batch_op.alter_column("salary_max", existing_type=sa.Integer(), nullable=False)
