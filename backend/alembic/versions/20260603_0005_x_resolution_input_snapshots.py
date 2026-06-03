"""x resolution input snapshots

Revision ID: 20260603_0005
Revises: 20260603_0004
Create Date: 2026-06-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260603_0005"
down_revision: Union[str, Sequence[str], None] = "20260603_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "x_resolution_tasks",
        sa.Column("input_snapshot_schema_version", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "x_resolution_tasks",
        sa.Column("input_snapshot_json", sa.Text(), nullable=True),
    )
    op.add_column(
        "x_resolution_tasks",
        sa.Column("input_snapshot_hash_sha256", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("x_resolution_tasks", "input_snapshot_hash_sha256")
    op.drop_column("x_resolution_tasks", "input_snapshot_json")
    op.drop_column("x_resolution_tasks", "input_snapshot_schema_version")
