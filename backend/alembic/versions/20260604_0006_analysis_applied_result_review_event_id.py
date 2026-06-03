"""analysis applied result review event id

Revision ID: 20260604_0006
Revises: 20260603_0005
Create Date: 2026-06-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260604_0006"
down_revision: Union[str, Sequence[str], None] = "20260603_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "analysis_applied_results",
        sa.Column("review_event_id", sa.String(length=32), nullable=True),
    )
    op.create_index(
        op.f("ix_analysis_applied_results_review_event_id"),
        "analysis_applied_results",
        ["review_event_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_analysis_applied_results_review_event_id"),
        table_name="analysis_applied_results",
    )
    op.drop_column("analysis_applied_results", "review_event_id")
