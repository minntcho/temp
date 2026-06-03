"""submission analysis queue links

Revision ID: 20260603_0004
Revises: 20260603_0003
Create Date: 2026-06-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260603_0004"
down_revision: Union[str, Sequence[str], None] = "20260603_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "submission_analysis_queue_links",
        sa.Column("link_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sub_id", sa.Integer(), nullable=False),
        sa.Column("act_id", sa.Integer(), nullable=True),
        sa.Column("synthetic_bundle_id", sa.String(length=100), nullable=False),
        sa.Column("analysis_run_id", sa.String(length=32), nullable=False),
        sa.Column("initial_result_id", sa.String(length=32), nullable=False),
        sa.Column("queue_item_id", sa.String(length=32), nullable=False),
        sa.Column("field_path", sa.String(length=100), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["act_id"], ["activity_data.act_id"]),
        sa.ForeignKeyConstraint(["sub_id"], ["submissions.sub_id"]),
        sa.PrimaryKeyConstraint("link_id"),
        sa.UniqueConstraint(
            "sub_id",
            "synthetic_bundle_id",
            "analysis_run_id",
            "queue_item_id",
            name="uq_submission_analysis_queue_links_queue_item",
        ),
    )
    op.create_index(
        op.f("ix_submission_analysis_queue_links_act_id"),
        "submission_analysis_queue_links",
        ["act_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_submission_analysis_queue_links_analysis_run_id"),
        "submission_analysis_queue_links",
        ["analysis_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_submission_analysis_queue_links_initial_result_id"),
        "submission_analysis_queue_links",
        ["initial_result_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_submission_analysis_queue_links_link_id"),
        "submission_analysis_queue_links",
        ["link_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_submission_analysis_queue_links_queue_item_id"),
        "submission_analysis_queue_links",
        ["queue_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_submission_analysis_queue_links_sub_id"),
        "submission_analysis_queue_links",
        ["sub_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_submission_analysis_queue_links_synthetic_bundle_id"),
        "submission_analysis_queue_links",
        ["synthetic_bundle_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_submission_analysis_queue_links_synthetic_bundle_id"),
        table_name="submission_analysis_queue_links",
    )
    op.drop_index(op.f("ix_submission_analysis_queue_links_sub_id"), table_name="submission_analysis_queue_links")
    op.drop_index(
        op.f("ix_submission_analysis_queue_links_queue_item_id"),
        table_name="submission_analysis_queue_links",
    )
    op.drop_index(op.f("ix_submission_analysis_queue_links_link_id"), table_name="submission_analysis_queue_links")
    op.drop_index(
        op.f("ix_submission_analysis_queue_links_initial_result_id"),
        table_name="submission_analysis_queue_links",
    )
    op.drop_index(
        op.f("ix_submission_analysis_queue_links_analysis_run_id"),
        table_name="submission_analysis_queue_links",
    )
    op.drop_index(op.f("ix_submission_analysis_queue_links_act_id"), table_name="submission_analysis_queue_links")
    op.drop_table("submission_analysis_queue_links")
