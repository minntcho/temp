from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from database.models import (
    AcceptedEmission,
    Product,
    ProductStructure,
    RollupSnapshot,
    RollupSnapshotItem,
    Submission,
)
from services.rollup_snapshot_command_service import RollupSnapshotCommandService


def test_creates_rollup_snapshot_items_from_accepted_emission_set():
    session = make_session()
    product, child, parent_emission, child_emission = create_product_tree_with_accepted_emissions(session)

    result = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )

    assert result["snapshot_id"] == "RS-0001"
    assert result["product_id"] == product.product_id
    assert result["reporting_period"] == "2026-06"
    assert result["total_tco2eq"] == 25.0
    assert result["status"] == "DRAFT"
    assert result["item_count"] == 2

    snapshot = session.query(RollupSnapshot).one()
    assert snapshot.snapshot_id == "RS-0001"
    assert snapshot.total_tco2eq == 25.0
    assert snapshot.created_by == "buyer-admin@local"

    items = (
        session.query(RollupSnapshotItem)
        .order_by(RollupSnapshotItem.snapshot_item_id)
        .all()
    )
    assert [item.accepted_emission_id for item in items] == [
        parent_emission.accepted_emission_id,
        child_emission.accepted_emission_id,
    ]
    assert items[0].product_id == product.product_id
    assert items[0].bom_edge_id is None
    assert items[0].bom_quantity == 1.0
    assert items[0].scaled_value_tco2eq == 5.0
    assert items[1].product_id == child.product_id
    assert items[1].bom_edge_id == "1"
    assert items[1].bom_quantity == 10.0
    assert items[1].scaled_value_tco2eq == 20.0
    assert {item.bucket for item in items} == {"accepted_emission"}


def test_rollup_snapshot_does_not_include_accepted_submission_without_accepted_emission():
    session = make_session()
    product = Product(product_name="Battery Pack")
    session.add(product)
    session.flush()
    session.add(
        Submission(
            product_id=product.product_id,
            reporting_month="2026-06",
            total_tco2eq=99.0,
            workflow_status="ACCEPTED",
        )
    )
    session.commit()

    result = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )

    assert result["total_tco2eq"] == 0.0
    assert result["item_count"] == 0
    assert session.query(RollupSnapshotItem).count() == 0


def test_rollup_snapshot_items_freeze_values_after_source_emission_changes():
    session = make_session()
    product, _child, _parent_emission, child_emission = create_product_tree_with_accepted_emissions(session)

    result = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    child_emission.value_tco2eq = 9.0
    session.commit()

    child_item = (
        session.query(RollupSnapshotItem)
        .filter(RollupSnapshotItem.accepted_emission_id == "AE-0002")
        .one()
    )
    snapshot = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == result["snapshot_id"]).one()
    assert child_item.scaled_value_tco2eq == 20.0
    assert snapshot.total_tco2eq == 25.0


def test_marks_draft_rollup_snapshot_ready_for_review():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )

    result = RollupSnapshotCommandService.mark_ready_for_review(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T11:00:00",
    )

    assert result["snapshot_id"] == "RS-0001"
    assert result["status"] == "READY_FOR_REVIEW"
    assert result["status_changed_by"] == "buyer-admin@local"
    assert result["status_changed_at"] == "2026-06-02T11:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0001").one()
    assert row.status == "READY_FOR_REVIEW"
    assert row.status_changed_by == "buyer-admin@local"
    assert row.status_changed_at == "2026-06-02T11:00:00"


def test_rejects_ready_for_review_transition_from_non_draft_snapshot():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    RollupSnapshotCommandService.mark_ready_for_review(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T11:00:00",
    )

    with pytest.raises(ValueError, match="READY_FOR_REVIEW"):
        RollupSnapshotCommandService.mark_ready_for_review(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T11:05:00",
        )


def test_marks_ready_for_review_rollup_snapshot_approved():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    RollupSnapshotCommandService.mark_ready_for_review(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T11:00:00",
    )

    result = RollupSnapshotCommandService.mark_approved(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T12:00:00",
    )

    assert result["snapshot_id"] == "RS-0001"
    assert result["status"] == "APPROVED"
    assert result["status_changed_by"] == "buyer-admin@local"
    assert result["status_changed_at"] == "2026-06-02T12:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0001").one()
    assert row.status == "APPROVED"
    assert row.status_changed_by == "buyer-admin@local"
    assert row.status_changed_at == "2026-06-02T12:00:00"


def test_rejects_approved_transition_from_draft_snapshot():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )

    with pytest.raises(ValueError, match="APPROVED"):
        RollupSnapshotCommandService.mark_approved(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T12:00:00",
        )


def create_product_tree_with_accepted_emissions(session):
    product = Product(product_name="Battery Pack", company_id=1)
    child = Product(product_name="Cell", company_id=2)
    session.add_all([product, child])
    session.flush()
    session.add(
        ProductStructure(
            parent_product_id=product.product_id,
            child_product_id=child.product_id,
            quantity=10,
        )
    )
    parent_submission = Submission(
        company_id=1,
        product_id=product.product_id,
        reporting_month="2026-06",
        total_tco2eq=500.0,
        workflow_status="ACCEPTED",
    )
    child_submission = Submission(
        company_id=2,
        product_id=child.product_id,
        reporting_month="2026-06",
        total_tco2eq=300.0,
        workflow_status="ACCEPTED",
    )
    session.add_all([parent_submission, child_submission])
    session.flush()
    parent_emission = make_accepted_emission(
        accepted_emission_id="AE-0001",
        submission=parent_submission,
        value_tco2eq=5.0,
    )
    child_emission = make_accepted_emission(
        accepted_emission_id="AE-0002",
        submission=child_submission,
        value_tco2eq=2.0,
    )
    session.add_all([parent_emission, child_emission])
    session.commit()
    return product, child, parent_emission, child_emission


def make_accepted_emission(
    *,
    accepted_emission_id: str,
    submission: Submission,
    value_tco2eq: float,
) -> AcceptedEmission:
    return AcceptedEmission(
        accepted_emission_id=accepted_emission_id,
        sub_id=submission.sub_id,
        product_id=submission.product_id,
        company_id=submission.company_id,
        reporting_month=submission.reporting_month,
        value_tco2eq=value_tco2eq,
        value_source="test_reviewed_value",
        source_authority="AnalysisReviewEvent+AnalysisAppliedResult",
        accepted_by="buyer-admin@local",
        accepted_at=f"{submission.reporting_month}-01T10:00:00",
        acceptance_basis={"test": True},
        lifecycle_status="CREATED",
        version=1,
    )


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()
