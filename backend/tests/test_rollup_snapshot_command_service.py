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

from database import models as db_models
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


def test_revokes_approved_rollup_snapshot_to_ready_for_review_and_records_event():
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
    RollupSnapshotCommandService.mark_approved(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T12:00:00",
    )

    result = RollupSnapshotCommandService.revoke_approval(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T12:30:00",
        reason="Supplier accepted emission issue discovered",
    )

    assert result["snapshot_id"] == "RS-0001"
    assert result["status"] == "READY_FOR_REVIEW"
    assert result["status_changed_by"] == "buyer-admin@local"
    assert result["status_changed_at"] == "2026-06-02T12:30:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0001").one()
    assert row.status == "READY_FOR_REVIEW"
    assert session.query(RollupSnapshotItem).count() == 2

    events = (
        session.query(db_models.RollupSnapshotStatusEvent)
        .order_by(db_models.RollupSnapshotStatusEvent.event_id)
        .all()
    )
    assert [(event.from_status, event.to_status) for event in events] == [
        ("DRAFT", "READY_FOR_REVIEW"),
        ("READY_FOR_REVIEW", "APPROVED"),
        ("APPROVED", "READY_FOR_REVIEW"),
    ]
    revoke_event = events[-1]
    assert revoke_event.snapshot_id == "RS-0001"
    assert revoke_event.actor == "buyer-admin@local"
    assert revoke_event.reason == "Supplier accepted emission issue discovered"
    assert revoke_event.created_at == "2026-06-02T12:30:00"


def test_rejects_revoke_approval_from_non_approved_snapshot():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )

    with pytest.raises(ValueError, match="READY_FOR_REVIEW"):
        RollupSnapshotCommandService.revoke_approval(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T12:30:00",
            reason="Supplier accepted emission issue discovered",
        )


def test_rejects_revoke_approval_from_published_snapshot():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    row.status = "PUBLISHED"
    session.commit()

    with pytest.raises(ValueError, match="READY_FOR_REVIEW"):
        RollupSnapshotCommandService.revoke_approval(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T12:30:00",
            reason="Supplier accepted emission issue discovered",
        )


def test_rejects_revoke_approval_without_reason():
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
    RollupSnapshotCommandService.mark_approved(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T12:00:00",
    )

    with pytest.raises(ValueError, match="reason"):
        RollupSnapshotCommandService.revoke_approval(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T12:30:00",
            reason=" ",
        )


def test_publishes_approved_rollup_snapshot_and_records_event():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)

    result = RollupSnapshotCommandService.mark_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T13:00:00",
    )

    assert result["snapshot_id"] == "RS-0001"
    assert result["status"] == "PUBLISHED"
    assert result["status_changed_by"] == "buyer-admin@local"
    assert result["status_changed_at"] == "2026-06-02T13:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0001").one()
    assert row.status == "PUBLISHED"
    assert session.query(RollupSnapshotItem).count() == 2

    events = (
        session.query(db_models.RollupSnapshotStatusEvent)
        .order_by(db_models.RollupSnapshotStatusEvent.event_id)
        .all()
    )
    assert [(event.from_status, event.to_status) for event in events] == [
        ("DRAFT", "READY_FOR_REVIEW"),
        ("READY_FOR_REVIEW", "APPROVED"),
        ("APPROVED", "PUBLISHED"),
    ]
    publish_event = events[-1]
    assert publish_event.snapshot_id == "RS-0001"
    assert publish_event.actor == "buyer-admin@local"
    assert publish_event.reason is None
    assert publish_event.created_at == "2026-06-02T13:00:00"


def test_rejects_publish_when_snapshot_item_source_emission_is_not_created():
    session = make_session()
    product, _child, _parent_emission, child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    child_emission.lifecycle_status = "REVOKED"
    session.commit()

    with pytest.raises(ValueError, match="accepted emissions are no longer publishable"):
        RollupSnapshotCommandService.mark_published(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T13:00:00",
        )

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "APPROVED"
    assert session.query(db_models.RollupSnapshotStatusEvent).count() == 2


def test_rejects_publish_from_draft_snapshot():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )

    with pytest.raises(ValueError, match="PUBLISHED"):
        RollupSnapshotCommandService.mark_published(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T13:00:00",
        )


def test_rejects_publish_from_ready_for_review_snapshot():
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

    with pytest.raises(ValueError, match="PUBLISHED"):
        RollupSnapshotCommandService.mark_published(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T13:00:00",
        )


def test_rejects_revoke_approval_after_publish():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    RollupSnapshotCommandService.mark_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T13:00:00",
    )

    with pytest.raises(ValueError, match="READY_FOR_REVIEW"):
        RollupSnapshotCommandService.revoke_approval(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T13:30:00",
            reason="Published value cannot be reverted",
        )


def test_retracts_published_rollup_snapshot_and_records_event():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = create_published_rollup_snapshot(session, product.product_id)

    result = RollupSnapshotCommandService.retract_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T14:00:00",
        reason="Published package contains a supplier correction",
    )

    assert result["snapshot_id"] == "RS-0001"
    assert result["status"] == "RETRACTED"
    assert result["status_changed_by"] == "buyer-admin@local"
    assert result["status_changed_at"] == "2026-06-02T14:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0001").one()
    assert row.status == "RETRACTED"
    assert session.query(RollupSnapshotItem).count() == 2

    events = (
        session.query(db_models.RollupSnapshotStatusEvent)
        .order_by(db_models.RollupSnapshotStatusEvent.event_id)
        .all()
    )
    assert [(event.from_status, event.to_status) for event in events] == [
        ("DRAFT", "READY_FOR_REVIEW"),
        ("READY_FOR_REVIEW", "APPROVED"),
        ("APPROVED", "PUBLISHED"),
        ("PUBLISHED", "RETRACTED"),
    ]
    retract_event = events[-1]
    assert retract_event.snapshot_id == "RS-0001"
    assert retract_event.actor == "buyer-admin@local"
    assert retract_event.reason == "Published package contains a supplier correction"
    assert retract_event.created_at == "2026-06-02T14:00:00"


def test_rejects_retract_from_approved_snapshot():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)

    with pytest.raises(ValueError, match="RETRACTED"):
        RollupSnapshotCommandService.retract_published(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T14:00:00",
            reason="Published package contains a supplier correction",
        )


def test_rejects_retract_without_reason():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = create_published_rollup_snapshot(session, product.product_id)

    with pytest.raises(ValueError, match="reason"):
        RollupSnapshotCommandService.retract_published(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T14:00:00",
            reason=" ",
        )


def test_retracted_snapshot_cannot_be_republished():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    snapshot = create_published_rollup_snapshot(session, product.product_id)
    RollupSnapshotCommandService.retract_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T14:00:00",
        reason="Published package contains a supplier correction",
    )

    with pytest.raises(ValueError, match="PUBLISHED"):
        RollupSnapshotCommandService.mark_published(
            session,
            snapshot["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T14:30:00",
        )


def test_supersedes_published_rollup_snapshot_with_replacement_and_records_event():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    replacement = create_published_rollup_snapshot(session, product.product_id)

    result = RollupSnapshotCommandService.supersede_published(
        session,
        original["snapshot_id"],
        replacement_snapshot_id=replacement["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T15:00:00",
        reason="Replacement package corrects supplier activity data",
    )

    assert result["snapshot_id"] == "RS-0001"
    assert result["status"] == "SUPERSEDED"
    assert result["status_changed_by"] == "buyer-admin@local"
    assert result["status_changed_at"] == "2026-06-02T15:00:00"
    assert result["item_count"] == 2

    original_row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0001").one()
    replacement_row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0002").one()
    assert original_row.status == "SUPERSEDED"
    assert replacement_row.status == "PUBLISHED"
    assert session.query(RollupSnapshotItem).count() == 4

    original_events = (
        session.query(db_models.RollupSnapshotStatusEvent)
        .filter(db_models.RollupSnapshotStatusEvent.snapshot_id == "RS-0001")
        .order_by(db_models.RollupSnapshotStatusEvent.event_id)
        .all()
    )
    assert [(event.from_status, event.to_status) for event in original_events] == [
        ("DRAFT", "READY_FOR_REVIEW"),
        ("READY_FOR_REVIEW", "APPROVED"),
        ("APPROVED", "PUBLISHED"),
        ("PUBLISHED", "SUPERSEDED"),
    ]
    supersede_event = original_events[-1]
    assert supersede_event.replacement_snapshot_id == "RS-0002"
    assert supersede_event.actor == "buyer-admin@local"
    assert supersede_event.reason == "Replacement package corrects supplier activity data"
    assert supersede_event.created_at == "2026-06-02T15:00:00"


def test_rejects_supersede_with_missing_replacement_snapshot():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)

    with pytest.raises(KeyError, match="replacement rollup snapshot not found"):
        RollupSnapshotCommandService.supersede_published(
            session,
            original["snapshot_id"],
            replacement_snapshot_id="RS-9999",
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T15:00:00",
            reason="Replacement package corrects supplier activity data",
        )


def test_rejects_supersede_with_non_published_replacement_snapshot():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    replacement = create_approved_rollup_snapshot(session, product.product_id)

    with pytest.raises(ValueError, match="replacement rollup snapshot"):
        RollupSnapshotCommandService.supersede_published(
            session,
            original["snapshot_id"],
            replacement_snapshot_id=replacement["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T15:00:00",
            reason="Replacement package corrects supplier activity data",
        )


def test_rejects_supersede_without_reason():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    replacement = create_published_rollup_snapshot(session, product.product_id)

    with pytest.raises(ValueError, match="reason"):
        RollupSnapshotCommandService.supersede_published(
            session,
            original["snapshot_id"],
            replacement_snapshot_id=replacement["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T15:00:00",
            reason=" ",
        )


def test_superseded_snapshot_cannot_be_retracted_or_republished():
    session = make_session()
    product, _child, _parent_emission, _child_emission = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    replacement = create_published_rollup_snapshot(session, product.product_id)
    RollupSnapshotCommandService.supersede_published(
        session,
        original["snapshot_id"],
        replacement_snapshot_id=replacement["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T15:00:00",
        reason="Replacement package corrects supplier activity data",
    )

    with pytest.raises(ValueError, match="RETRACTED"):
        RollupSnapshotCommandService.retract_published(
            session,
            original["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T15:30:00",
            reason="Superseded package cannot be retracted again",
        )
    with pytest.raises(ValueError, match="PUBLISHED"):
        RollupSnapshotCommandService.mark_published(
            session,
            original["snapshot_id"],
            changed_by="buyer-admin@local",
            changed_at="2026-06-02T15:40:00",
        )


def create_approved_rollup_snapshot(session, product_id: int):
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product_id,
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
    return RollupSnapshotCommandService.mark_approved(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T12:00:00",
    )


def create_published_rollup_snapshot(session, product_id: int):
    snapshot = create_approved_rollup_snapshot(session, product_id)
    return RollupSnapshotCommandService.mark_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_at="2026-06-02T13:00:00",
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
