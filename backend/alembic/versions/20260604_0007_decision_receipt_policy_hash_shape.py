"""decision receipt policy hash shape

Revision ID: 20260604_0007
Revises: 20260604_0006
Create Date: 2026-06-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260604_0007"
down_revision: Union[str, Sequence[str], None] = "20260604_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "decision_receipts",
        sa.Column("policy_bundle_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "decision_receipts",
        sa.Column("action_gate_hash", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("decision_receipts", "action_gate_hash")
    op.drop_column("decision_receipts", "policy_bundle_hash")
