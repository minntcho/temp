"""drop audit logs

Revision ID: 20260603_0003
Revises: 20260603_0002
Create Date: 2026-06-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260603_0003"
down_revision: Union[str, Sequence[str], None] = "20260603_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index(op.f("ix_audit_logs_audit_id"), table_name="audit_logs")
    op.drop_table("audit_logs")


def downgrade() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("audit_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sub_id", sa.Integer(), nullable=True),
        sa.Column("snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["sub_id"], ["submissions.sub_id"]),
        sa.PrimaryKeyConstraint("audit_id"),
        sa.UniqueConstraint("sub_id"),
    )
    op.create_index(op.f("ix_audit_logs_audit_id"), "audit_logs", ["audit_id"], unique=False)
