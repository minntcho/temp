"""decision receipts

Revision ID: 20260603_0002
Revises: 20260602_0001
Create Date: 2026-06-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260603_0002"
down_revision: Union[str, Sequence[str], None] = "20260602_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "decision_receipts",
        sa.Column("decision_receipt_id", sa.String(length=32), nullable=False),
        sa.Column("status_event_id", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("subject_type", sa.String(length=80), nullable=False),
        sa.Column("subject_id", sa.String(length=64), nullable=False),
        sa.Column("actor_user_id", sa.String(length=100), nullable=False),
        sa.Column("actor_company_id", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.String(length=40), nullable=False),
        sa.Column("input_payload_schema_version", sa.String(length=80), nullable=False),
        sa.Column("input_payload_hash", sa.String(length=64), nullable=False),
        sa.Column("result_payload_schema_version", sa.String(length=80), nullable=False),
        sa.Column("result_payload_hash", sa.String(length=64), nullable=False),
        sa.Column("reproducibility_level", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["actor_company_id"], ["companies.company_id"]),
        sa.ForeignKeyConstraint(["status_event_id"], ["rollup_snapshot_status_events.event_id"]),
        sa.PrimaryKeyConstraint("decision_receipt_id"),
        sa.UniqueConstraint("status_event_id"),
    )
    op.create_index(
        op.f("ix_decision_receipts_actor_company_id"),
        "decision_receipts",
        ["actor_company_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_decision_receipts_decision_receipt_id"),
        "decision_receipts",
        ["decision_receipt_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_decision_receipts_status_event_id"),
        "decision_receipts",
        ["status_event_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_decision_receipts_subject_id"),
        "decision_receipts",
        ["subject_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_decision_receipts_subject_id"), table_name="decision_receipts")
    op.drop_index(op.f("ix_decision_receipts_status_event_id"), table_name="decision_receipts")
    op.drop_index(op.f("ix_decision_receipts_decision_receipt_id"), table_name="decision_receipts")
    op.drop_index(op.f("ix_decision_receipts_actor_company_id"), table_name="decision_receipts")
    op.drop_table("decision_receipts")
