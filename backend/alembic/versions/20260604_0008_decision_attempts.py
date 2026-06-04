"""decision attempts

Revision ID: 20260604_0008
Revises: 20260604_0007
Create Date: 2026-06-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260604_0008"
down_revision: Union[str, Sequence[str], None] = "20260604_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "decision_attempts",
        sa.Column("decision_attempt_id", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("subject_type", sa.String(length=80), nullable=False),
        sa.Column("subject_id", sa.String(length=64), nullable=False),
        sa.Column("actor_user_id", sa.String(length=100), nullable=False),
        sa.Column("actor_company_id", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.String(length=40), nullable=False),
        sa.Column("deny_stage", sa.String(length=40), nullable=False),
        sa.Column("deny_reason", sa.String(length=80), nullable=False),
        sa.Column("request_path", sa.String(length=255), nullable=False),
        sa.Column("request_method", sa.String(length=12), nullable=False),
        sa.Column("created_at", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["actor_company_id"], ["companies.company_id"]),
        sa.PrimaryKeyConstraint("decision_attempt_id"),
    )
    op.create_index(
        op.f("ix_decision_attempts_actor_company_id"),
        "decision_attempts",
        ["actor_company_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_decision_attempts_decision_attempt_id"),
        "decision_attempts",
        ["decision_attempt_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_decision_attempts_subject_id"),
        "decision_attempts",
        ["subject_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_decision_attempts_subject_id"), table_name="decision_attempts")
    op.drop_index(op.f("ix_decision_attempts_decision_attempt_id"), table_name="decision_attempts")
    op.drop_index(op.f("ix_decision_attempts_actor_company_id"), table_name="decision_attempts")
    op.drop_table("decision_attempts")
