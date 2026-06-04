from __future__ import annotations

import re
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database import models as db_models
from database.connection import Base, get_db
from database.models import AcceptedEmission, Product, ProductStructure, RollupSnapshot, RollupSnapshotItem, Submission
from main import app
from routes.auth import get_current_user
from services.decision_attempt_service import DecisionAttemptService
from services.rollup_snapshot_command_service import RollupSnapshotCommandService


def test_create_rollup_snapshot_route_uses_authenticated_user_and_command_boundary():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            "/api/rollup-snapshots",
            json={
                "product_id": product.product_id,
                "reporting_period": "2026-06",
                "created_at": "2026-06-02T10:00:00",
                "created_by": "payload-spoof@local",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "success"
    assert_runtime_id(payload["data"]["snapshot_id"], "RS")
    assert payload["data"]["product_id"] == product.product_id
    assert payload["data"]["reporting_period"] == "2026-06"
    assert payload["data"]["total_tco2eq"] == 25.0
    assert payload["data"]["item_count"] == 2
    assert payload["data"]["created_by"] == "buyer-admin@local"

    snapshot = session.query(RollupSnapshot).one()
    assert snapshot.snapshot_id == payload["data"]["snapshot_id"]
    assert snapshot.created_by == "buyer-admin@local"
    assert snapshot.created_at == "2026-06-02T10:00:00"
    assert session.query(RollupSnapshotItem).count() == 2


def test_create_rollup_snapshot_route_returns_not_found_for_missing_product():
    session = make_session()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            "/api/rollup-snapshots",
            json={
                "product_id": 404,
                "reporting_period": "2026-06",
                "created_at": "2026-06-02T10:00:00",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "product not found" in response.json()["detail"]


def test_create_rollup_snapshot_route_rejects_supplier_tier_user():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.post(
            "/api/rollup-snapshots",
            json={
                "product_id": product.product_id,
                "reporting_period": "2026-06",
                "created_at": "2026-06-02T10:00:00",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    assert session.query(RollupSnapshot).count() == 0
    assert session.query(RollupSnapshotItem).count() == 0


def test_mark_ready_for_review_route_uses_authenticated_user():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/ready-for-review",
            json={
                "changed_at": "2026-06-02T11:00:00",
                "changed_by": "payload-spoof@local",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["snapshot_id"] == snapshot["snapshot_id"]
    assert payload["data"]["status"] == "READY_FOR_REVIEW"
    assert payload["data"]["status_changed_by"] == "buyer-admin@local"
    assert payload["data"]["status_changed_at"] == "2026-06-02T11:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "READY_FOR_REVIEW"
    assert row.status_changed_by == "buyer-admin@local"


def test_mark_ready_for_review_route_rejects_invalid_transition():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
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
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/ready-for-review",
            json={"changed_at": "2026-06-02T11:05:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "READY_FOR_REVIEW" in response.json()["detail"]


def test_approve_route_uses_authenticated_user():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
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
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/approve",
            json={
                "changed_at": "2026-06-02T12:00:00",
                "changed_by": "payload-spoof@local",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["snapshot_id"] == snapshot["snapshot_id"]
    assert payload["data"]["status"] == "APPROVED"
    assert payload["data"]["status_changed_by"] == "buyer-admin@local"
    assert payload["data"]["status_changed_at"] == "2026-06-02T12:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "APPROVED"
    assert row.status_changed_by == "buyer-admin@local"

    receipt = session.query(db_models.DecisionReceipt).one()
    assert receipt.action == "rollup_snapshot.approve"
    assert receipt.actor_user_id == "buyer-admin@local"
    assert receipt.actor_company_id == 1


def test_approve_route_rejects_invalid_transition():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/approve",
            json={"changed_at": "2026-06-02T12:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "APPROVED" in response.json()["detail"]
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "DRAFT"
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.approve")
        .count()
        == 0
    )
    assert_command_guard_decision_attempt(
        session,
        action="rollup_snapshot.approve",
        snapshot_id=snapshot["snapshot_id"],
        deny_reason="invalid_status_transition",
        request_path=f"/api/rollup-snapshots/{snapshot['snapshot_id']}/approve",
    )


def test_approve_route_rejects_supplier_tier_user_with_decision_attempt():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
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
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/approve",
            json={"changed_at": "2026-06-02T12:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "READY_FOR_REVIEW"
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.approve")
        .count()
        == 0
    )
    assert_authz_decision_attempt(
        session,
        action="rollup_snapshot.approve",
        snapshot_id=snapshot["snapshot_id"],
        request_path=f"/api/rollup-snapshots/{snapshot['snapshot_id']}/approve",
    )


def test_revoke_approval_route_uses_authenticated_user_and_records_event():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/revoke-approval",
            json={
                "changed_at": "2026-06-02T12:30:00",
                "changed_by": "payload-spoof@local",
                "reason": "Supplier accepted emission issue discovered",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["snapshot_id"] == snapshot["snapshot_id"]
    assert payload["data"]["status"] == "READY_FOR_REVIEW"
    assert payload["data"]["status_changed_by"] == "buyer-admin@local"
    assert payload["data"]["status_changed_at"] == "2026-06-02T12:30:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "READY_FOR_REVIEW"
    assert row.status_changed_by == "buyer-admin@local"
    assert session.query(RollupSnapshotItem).count() == 2

    events = (
        session.query(db_models.RollupSnapshotStatusEvent)
        .order_by(db_models.RollupSnapshotStatusEvent.created_at)
        .all()
    )
    assert [(event.from_status, event.to_status) for event in events] == [
        ("DRAFT", "READY_FOR_REVIEW"),
        ("READY_FOR_REVIEW", "APPROVED"),
        ("APPROVED", "READY_FOR_REVIEW"),
    ]
    revoke_event = events[-1]
    assert_runtime_id(revoke_event.event_id, "RSSE")
    assert revoke_event.snapshot_id == snapshot["snapshot_id"]
    assert revoke_event.actor == "buyer-admin@local"
    assert revoke_event.reason == "Supplier accepted emission issue discovered"
    assert revoke_event.created_at == "2026-06-02T12:30:00"


def test_revoke_approval_route_rejects_invalid_transition():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/revoke-approval",
            json={
                "changed_at": "2026-06-02T12:30:00",
                "reason": "Supplier accepted emission issue discovered",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "READY_FOR_REVIEW" in response.json()["detail"]


def test_revoke_approval_route_rejects_published_snapshot():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    row.status = "PUBLISHED"
    session.commit()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/revoke-approval",
            json={
                "changed_at": "2026-06-02T12:30:00",
                "reason": "Supplier accepted emission issue discovered",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "READY_FOR_REVIEW" in response.json()["detail"]


def test_revoke_approval_route_rejects_blank_reason():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/revoke-approval",
            json={
                "changed_at": "2026-06-02T12:30:00",
                "reason": " ",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


def test_revoke_approval_route_rejects_supplier_tier_user():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/revoke-approval",
            json={
                "changed_at": "2026-06-02T12:30:00",
                "reason": "Supplier accepted emission issue discovered",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "APPROVED"


def test_publish_route_uses_authenticated_user_and_records_event():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish",
            json={
                "changed_at": "2026-06-02T13:00:00",
                "changed_by": "payload-spoof@local",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["snapshot_id"] == snapshot["snapshot_id"]
    assert payload["data"]["status"] == "PUBLISHED"
    assert payload["data"]["status_changed_by"] == "buyer-admin@local"
    assert payload["data"]["status_changed_at"] == "2026-06-02T13:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "PUBLISHED"
    assert row.status_changed_by == "buyer-admin@local"
    assert session.query(RollupSnapshotItem).count() == 2

    events = (
        session.query(db_models.RollupSnapshotStatusEvent)
        .order_by(db_models.RollupSnapshotStatusEvent.created_at)
        .all()
    )
    assert [(event.from_status, event.to_status) for event in events] == [
        ("DRAFT", "READY_FOR_REVIEW"),
        ("READY_FOR_REVIEW", "APPROVED"),
        ("APPROVED", "PUBLISHED"),
    ]
    publish_event = events[-1]
    assert_runtime_id(publish_event.event_id, "RSSE")
    assert publish_event.snapshot_id == snapshot["snapshot_id"]
    assert publish_event.actor == "buyer-admin@local"
    assert publish_event.reason is None
    assert publish_event.created_at == "2026-06-02T13:00:00"

    receipt = (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.publish")
        .one()
    )
    assert receipt.status_event_id == publish_event.event_id
    assert receipt.action == "rollup_snapshot.publish"
    assert receipt.subject_type == "RollupSnapshot"
    assert_runtime_id(receipt.decision_receipt_id, "DR")
    assert receipt.subject_id == snapshot["snapshot_id"]
    assert receipt.actor_user_id == "buyer-admin@local"
    assert receipt.actor_company_id == 1
    assert receipt.outcome == "ALLOW"
    assert receipt.reproducibility_level == "implementation_bound"
    assert session.query(db_models.DecisionAttempt).count() == 0


def test_publish_route_rejects_snapshot_with_non_created_source_emission():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    child_emission = session.query(AcceptedEmission).filter(AcceptedEmission.accepted_emission_id == "AE-0002").one()
    child_emission.lifecycle_status = "REVOKED"
    session.commit()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish",
            json={"changed_at": "2026-06-02T13:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "accepted emissions are no longer publishable" in response.json()["detail"]
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "APPROVED"
    assert session.query(db_models.RollupSnapshotStatusEvent).count() == 2
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.publish")
        .count()
        == 0
    )

    attempt = session.query(db_models.DecisionAttempt).one()
    assert_runtime_id(attempt.decision_attempt_id, "DA")
    assert attempt.action == "rollup_snapshot.publish"
    assert attempt.subject_type == "RollupSnapshot"
    assert attempt.subject_id == snapshot["snapshot_id"]
    assert attempt.actor_user_id == "buyer-admin@local"
    assert attempt.actor_company_id == 1
    assert attempt.outcome == "DENY"
    assert attempt.deny_stage == "COMMAND_GUARD"
    assert attempt.deny_reason == "source_emission_not_publishable"
    assert attempt.request_path == f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish"
    assert attempt.request_method == "POST"


def test_publish_route_rejects_invalid_transition():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish",
            json={"changed_at": "2026-06-02T13:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "PUBLISHED" in response.json()["detail"]

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "DRAFT"
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.publish")
        .count()
        == 0
    )

    attempt = session.query(db_models.DecisionAttempt).one()
    assert_runtime_id(attempt.decision_attempt_id, "DA")
    assert attempt.action == "rollup_snapshot.publish"
    assert attempt.subject_type == "RollupSnapshot"
    assert attempt.subject_id == snapshot["snapshot_id"]
    assert attempt.actor_user_id == "buyer-admin@local"
    assert attempt.actor_company_id == 1
    assert attempt.outcome == "DENY"
    assert attempt.deny_stage == "COMMAND_GUARD"
    assert attempt.deny_reason == "invalid_status_transition"
    assert attempt.request_path == f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish"
    assert attempt.request_method == "POST"


def test_publish_route_rejects_supplier_tier_user():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish",
            json={"changed_at": "2026-06-02T13:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "APPROVED"
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.publish")
        .count()
        == 0
    )

    attempt = session.query(db_models.DecisionAttempt).one()
    assert_runtime_id(attempt.decision_attempt_id, "DA")
    assert attempt.action == "rollup_snapshot.publish"
    assert attempt.subject_type == "RollupSnapshot"
    assert attempt.subject_id == snapshot["snapshot_id"]
    assert attempt.actor_user_id == "supplier-admin@local"
    assert attempt.actor_company_id == 2
    assert attempt.outcome == "DENY"
    assert attempt.deny_stage == "AUTHZ"
    assert attempt.deny_reason == "missing_required_action"
    assert attempt.request_path == f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish"
    assert attempt.request_method == "POST"


def test_publish_route_rejects_anonymous_request_without_decision_attempt():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish",
            json={"changed_at": "2026-06-02T13:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "APPROVED"
    assert session.query(db_models.DecisionAttempt).count() == 0


def test_list_decision_attempts_route_returns_recorded_denial_history():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        denied_response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish",
            json={"changed_at": "2026-06-02T13:00:00"},
        )
        app.dependency_overrides[get_current_user] = fake_buyer_user
        response = client.get(f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-attempts")
    finally:
        app.dependency_overrides.clear()

    assert denied_response.status_code == 403
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"

    attempt = session.query(db_models.DecisionAttempt).one()
    assert payload["data"] == [
        {
            "decision_attempt_id": attempt.decision_attempt_id,
            "action": "rollup_snapshot.publish",
            "subject_type": "RollupSnapshot",
            "subject_id": snapshot["snapshot_id"],
            "actor_user_id": "supplier-admin@local",
            "actor_company_id": 2,
            "outcome": "DENY",
            "deny_stage": "AUTHZ",
            "deny_reason": "missing_required_action",
            "request_path": f"/api/rollup-snapshots/{snapshot['snapshot_id']}/publish",
            "request_method": "POST",
            "created_at": attempt.created_at,
        }
    ]


def test_list_decision_attempts_route_returns_404_for_missing_snapshot():
    session = make_session()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get("/api/rollup-snapshots/RS-NOPE/decision-attempts")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "rollup snapshot not found" in response.json()["detail"]


def test_list_decision_evidence_route_returns_receipts_and_attempts_timeline():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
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
    DecisionAttemptService.record_command_guard_denied_attempt(
        session,
        action="rollup_snapshot.approve",
        subject_type="RollupSnapshot",
        subject_id=snapshot["snapshot_id"],
        actor=fake_buyer_user(),
        deny_reason="invalid_status_transition",
        request_path=f"/api/rollup-snapshots/{snapshot['snapshot_id']}/approve",
        request_method="POST",
        created_at="2026-06-02T11:30:00",
    )
    RollupSnapshotCommandService.mark_approved(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_by_company_id=1,
        changed_at="2026-06-02T12:00:00",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-evidence")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"

    attempt = session.query(db_models.DecisionAttempt).one()
    receipt = session.query(db_models.DecisionReceipt).one()
    assert payload["data"] == [
        {
            "evidence_type": "attempt",
            "decision_attempt_id": attempt.decision_attempt_id,
            "action": "rollup_snapshot.approve",
            "subject_type": "RollupSnapshot",
            "subject_id": snapshot["snapshot_id"],
            "actor_user_id": "buyer-admin@local",
            "actor_company_id": 1,
            "outcome": "DENY",
            "deny_stage": "COMMAND_GUARD",
            "deny_reason": "invalid_status_transition",
            "request_path": f"/api/rollup-snapshots/{snapshot['snapshot_id']}/approve",
            "request_method": "POST",
            "created_at": "2026-06-02T11:30:00",
        },
        {
            "evidence_type": "receipt",
            "decision_receipt_id": receipt.decision_receipt_id,
            "status_event_id": receipt.status_event_id,
            "action": "rollup_snapshot.approve",
            "subject_type": "RollupSnapshot",
            "subject_id": snapshot["snapshot_id"],
            "actor_user_id": "buyer-admin@local",
            "actor_company_id": 1,
            "outcome": "ALLOW",
            "input_payload_schema_version": "rollup_approve_input_payload.v1",
            "input_payload_hash": receipt.input_payload_hash,
            "result_payload_schema_version": "rollup_approve_result_payload.v1",
            "result_payload_hash": receipt.result_payload_hash,
            "policy_bundle_hash": receipt.policy_bundle_hash,
            "action_gate_hash": receipt.action_gate_hash,
            "reproducibility_level": "implementation_bound",
            "created_at": "2026-06-02T12:00:00",
        },
    ]


def test_list_decision_evidence_route_returns_404_for_missing_snapshot():
    session = make_session()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get("/api/rollup-snapshots/RS-NOPE/decision-evidence")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "rollup snapshot not found" in response.json()["detail"]


def test_get_publish_decision_receipt_route_returns_recorded_hashes():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    RollupSnapshotCommandService.mark_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_by_company_id=1,
        changed_at="2026-06-02T13:00:00",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-receipt")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"

    data = payload["data"]
    receipt = (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.publish")
        .one()
    )
    assert data == {
        "decision_receipt_id": receipt.decision_receipt_id,
        "status_event_id": receipt.status_event_id,
        "action": "rollup_snapshot.publish",
        "subject_type": "RollupSnapshot",
        "subject_id": snapshot["snapshot_id"],
        "actor_user_id": "buyer-admin@local",
        "actor_company_id": 1,
        "outcome": "ALLOW",
        "input_payload_schema_version": "rollup_publish_input_payload.v1",
        "input_payload_hash": receipt.input_payload_hash,
        "result_payload_schema_version": "rollup_publish_result_payload.v1",
        "result_payload_hash": receipt.result_payload_hash,
        "policy_bundle_hash": receipt.policy_bundle_hash,
        "action_gate_hash": receipt.action_gate_hash,
        "reproducibility_level": "implementation_bound",
        "created_at": "2026-06-02T13:00:00",
    }
    assert re.fullmatch(r"[0-9a-f]{64}", data["policy_bundle_hash"])
    assert re.fullmatch(r"[0-9a-f]{64}", data["action_gate_hash"])
    assert "input_payload" not in data
    assert "result_payload" not in data


def test_verify_decision_receipt_policy_hashes_route_returns_current_matches():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    RollupSnapshotCommandService.mark_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_by_company_id=1,
        changed_at="2026-06-02T13:00:00",
    )
    receipt = (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.publish")
        .one()
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-receipts/"
            f"{receipt.decision_receipt_id}/policy-verification"
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"] == {
        "decision_receipt_id": receipt.decision_receipt_id,
        "action": "rollup_snapshot.publish",
        "subject_type": "RollupSnapshot",
        "subject_id": snapshot["snapshot_id"],
        "reproducibility_level": "implementation_bound",
        "verification_mode": "current_implementation_fingerprint",
        "stored_policy_bundle_hash": receipt.policy_bundle_hash,
        "current_policy_bundle_hash": receipt.policy_bundle_hash,
        "policy_bundle_hash_matches": True,
        "stored_action_gate_hash": receipt.action_gate_hash,
        "current_action_gate_hash": receipt.action_gate_hash,
        "action_gate_hash_matches": True,
    }


def test_verify_decision_receipt_policy_hashes_route_detects_tampering():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    RollupSnapshotCommandService.mark_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_by_company_id=1,
        changed_at="2026-06-02T13:00:00",
    )
    receipt = (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.publish")
        .one()
    )
    original_action_gate_hash = receipt.action_gate_hash
    receipt.policy_bundle_hash = "0" * 64
    session.commit()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-receipts/"
            f"{receipt.decision_receipt_id}/policy-verification"
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["stored_policy_bundle_hash"] == "0" * 64
    assert re.fullmatch(r"[0-9a-f]{64}", data["current_policy_bundle_hash"])
    assert data["policy_bundle_hash_matches"] is False
    assert data["stored_action_gate_hash"] == original_action_gate_hash
    assert data["current_action_gate_hash"] == original_action_gate_hash
    assert data["action_gate_hash_matches"] is True


def test_verify_decision_receipt_policy_hashes_route_scopes_receipt_to_snapshot():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    first = create_published_rollup_snapshot(session, product.product_id)
    second = create_published_rollup_snapshot(session, product.product_id)
    first_receipt = (
        session.query(db_models.DecisionReceipt)
        .filter(
            db_models.DecisionReceipt.subject_id == first["snapshot_id"],
            db_models.DecisionReceipt.action == "rollup_snapshot.publish",
        )
        .one()
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(
            f"/api/rollup-snapshots/{second['snapshot_id']}/decision-receipts/"
            f"{first_receipt.decision_receipt_id}/policy-verification"
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "decision receipt not found" in response.json()["detail"]


def test_get_publish_decision_receipt_route_returns_404_before_publish():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-receipt")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "decision receipt not found" in response.json()["detail"]


def test_list_decision_receipts_route_returns_recorded_receipt_history():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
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
        changed_by_company_id=1,
        changed_at="2026-06-02T12:00:00",
    )
    RollupSnapshotCommandService.mark_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_by_company_id=1,
        changed_at="2026-06-02T13:00:00",
    )
    RollupSnapshotCommandService.retract_published(
        session,
        snapshot["snapshot_id"],
        changed_by="buyer-admin@local",
        changed_by_company_id=1,
        changed_at="2026-06-02T14:00:00",
        reason="Published package contains a supplier correction",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-receipts")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"

    receipts = (
        session.query(db_models.DecisionReceipt)
        .order_by(db_models.DecisionReceipt.created_at)
        .all()
    )
    assert payload["data"] == [
        {
            "decision_receipt_id": receipts[0].decision_receipt_id,
            "status_event_id": receipts[0].status_event_id,
            "action": "rollup_snapshot.approve",
            "subject_type": "RollupSnapshot",
            "subject_id": snapshot["snapshot_id"],
            "actor_user_id": "buyer-admin@local",
            "actor_company_id": 1,
            "outcome": "ALLOW",
            "input_payload_schema_version": "rollup_approve_input_payload.v1",
            "input_payload_hash": receipts[0].input_payload_hash,
            "result_payload_schema_version": "rollup_approve_result_payload.v1",
            "result_payload_hash": receipts[0].result_payload_hash,
            "policy_bundle_hash": receipts[0].policy_bundle_hash,
            "action_gate_hash": receipts[0].action_gate_hash,
            "reproducibility_level": "implementation_bound",
            "created_at": "2026-06-02T12:00:00",
        },
        {
            "decision_receipt_id": receipts[1].decision_receipt_id,
            "status_event_id": receipts[1].status_event_id,
            "action": "rollup_snapshot.publish",
            "subject_type": "RollupSnapshot",
            "subject_id": snapshot["snapshot_id"],
            "actor_user_id": "buyer-admin@local",
            "actor_company_id": 1,
            "outcome": "ALLOW",
            "input_payload_schema_version": "rollup_publish_input_payload.v1",
            "input_payload_hash": receipts[1].input_payload_hash,
            "result_payload_schema_version": "rollup_publish_result_payload.v1",
            "result_payload_hash": receipts[1].result_payload_hash,
            "policy_bundle_hash": receipts[1].policy_bundle_hash,
            "action_gate_hash": receipts[1].action_gate_hash,
            "reproducibility_level": "implementation_bound",
            "created_at": "2026-06-02T13:00:00",
        },
        {
            "decision_receipt_id": receipts[2].decision_receipt_id,
            "status_event_id": receipts[2].status_event_id,
            "action": "rollup_snapshot.retract",
            "subject_type": "RollupSnapshot",
            "subject_id": snapshot["snapshot_id"],
            "actor_user_id": "buyer-admin@local",
            "actor_company_id": 1,
            "outcome": "ALLOW",
            "input_payload_schema_version": "rollup_retract_input_payload.v1",
            "input_payload_hash": receipts[2].input_payload_hash,
            "result_payload_schema_version": "rollup_retract_result_payload.v1",
            "result_payload_hash": receipts[2].result_payload_hash,
            "policy_bundle_hash": receipts[2].policy_bundle_hash,
            "action_gate_hash": receipts[2].action_gate_hash,
            "reproducibility_level": "implementation_bound",
            "created_at": "2026-06-02T14:00:00",
        }
    ]


def test_list_decision_receipts_route_returns_empty_history_before_receipts_exist():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = RollupSnapshotCommandService.create_for_product(
        session,
        product.product_id,
        reporting_period="2026-06",
        created_by="buyer-admin@local",
        created_at="2026-06-02T10:00:00",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-receipts")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "success", "data": []}


def test_list_decision_receipts_route_returns_404_for_missing_snapshot():
    session = make_session()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get("/api/rollup-snapshots/RS-NOPE/decision-receipts")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "rollup snapshot not found" in response.json()["detail"]


def test_get_publish_decision_receipt_route_rejects_supplier_tier_user():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_published_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/rollup-snapshots/{snapshot['snapshot_id']}/decision-receipt")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403


def test_retract_route_uses_authenticated_user_and_records_event():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_published_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/retract",
            json={
                "changed_at": "2026-06-02T14:00:00",
                "changed_by": "payload-spoof@local",
                "reason": "Published package contains a supplier correction",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["snapshot_id"] == snapshot["snapshot_id"]
    assert payload["data"]["status"] == "RETRACTED"
    assert payload["data"]["status_changed_by"] == "buyer-admin@local"
    assert payload["data"]["status_changed_at"] == "2026-06-02T14:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "RETRACTED"
    assert row.status_changed_by == "buyer-admin@local"
    assert session.query(RollupSnapshotItem).count() == 2

    events = (
        session.query(db_models.RollupSnapshotStatusEvent)
        .order_by(db_models.RollupSnapshotStatusEvent.created_at)
        .all()
    )
    assert [(event.from_status, event.to_status) for event in events] == [
        ("DRAFT", "READY_FOR_REVIEW"),
        ("READY_FOR_REVIEW", "APPROVED"),
        ("APPROVED", "PUBLISHED"),
        ("PUBLISHED", "RETRACTED"),
    ]
    retract_event = events[-1]
    assert_runtime_id(retract_event.event_id, "RSSE")
    assert retract_event.snapshot_id == snapshot["snapshot_id"]
    assert retract_event.actor == "buyer-admin@local"
    assert retract_event.reason == "Published package contains a supplier correction"
    assert retract_event.created_at == "2026-06-02T14:00:00"

    receipt = (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.retract")
        .one()
    )
    assert receipt.status_event_id == retract_event.event_id
    assert receipt.subject_id == snapshot["snapshot_id"]
    assert receipt.actor_user_id == "buyer-admin@local"
    assert receipt.actor_company_id == 1
    assert receipt.input_payload_schema_version == "rollup_retract_input_payload.v1"
    assert receipt.result_payload_schema_version == "rollup_retract_result_payload.v1"
    assert receipt.outcome == "ALLOW"


def test_retract_route_rejects_invalid_transition():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/retract",
            json={
                "changed_at": "2026-06-02T14:00:00",
                "reason": "Published package contains a supplier correction",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "RETRACTED" in response.json()["detail"]
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "APPROVED"
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.retract")
        .count()
        == 0
    )
    assert_command_guard_decision_attempt(
        session,
        action="rollup_snapshot.retract",
        snapshot_id=snapshot["snapshot_id"],
        deny_reason="invalid_status_transition",
        request_path=f"/api/rollup-snapshots/{snapshot['snapshot_id']}/retract",
    )


def test_retract_route_rejects_blank_reason():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_published_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/retract",
            json={
                "changed_at": "2026-06-02T14:00:00",
                "reason": " ",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


def test_retract_route_rejects_supplier_tier_user():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    snapshot = create_published_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{snapshot['snapshot_id']}/retract",
            json={
                "changed_at": "2026-06-02T14:00:00",
                "reason": "Published package contains a supplier correction",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot["snapshot_id"]).one()
    assert row.status == "PUBLISHED"
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.retract")
        .count()
        == 0
    )
    assert_authz_decision_attempt(
        session,
        action="rollup_snapshot.retract",
        snapshot_id=snapshot["snapshot_id"],
        request_path=f"/api/rollup-snapshots/{snapshot['snapshot_id']}/retract",
    )


def test_supersede_route_uses_authenticated_user_and_records_replacement_event():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    replacement = create_published_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{original['snapshot_id']}/supersede",
            json={
                "changed_at": "2026-06-02T15:00:00",
                "changed_by": "payload-spoof@local",
                "replacement_snapshot_id": replacement["snapshot_id"],
                "reason": "Replacement package corrects supplier activity data",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["snapshot_id"] == original["snapshot_id"]
    assert payload["data"]["status"] == "SUPERSEDED"
    assert payload["data"]["status_changed_by"] == "buyer-admin@local"
    assert payload["data"]["status_changed_at"] == "2026-06-02T15:00:00"

    original_row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == original["snapshot_id"]).one()
    replacement_row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == replacement["snapshot_id"]).one()
    assert original_row.status == "SUPERSEDED"
    assert original_row.status_changed_by == "buyer-admin@local"
    assert replacement_row.status == "PUBLISHED"

    original_events = (
        session.query(db_models.RollupSnapshotStatusEvent)
        .filter(db_models.RollupSnapshotStatusEvent.snapshot_id == original["snapshot_id"])
        .order_by(db_models.RollupSnapshotStatusEvent.created_at)
        .all()
    )
    assert [(event.from_status, event.to_status) for event in original_events] == [
        ("DRAFT", "READY_FOR_REVIEW"),
        ("READY_FOR_REVIEW", "APPROVED"),
        ("APPROVED", "PUBLISHED"),
        ("PUBLISHED", "SUPERSEDED"),
    ]
    supersede_event = original_events[-1]
    assert_runtime_id(supersede_event.event_id, "RSSE")
    assert supersede_event.replacement_snapshot_id == replacement["snapshot_id"]
    assert supersede_event.actor == "buyer-admin@local"
    assert supersede_event.reason == "Replacement package corrects supplier activity data"
    assert supersede_event.created_at == "2026-06-02T15:00:00"

    receipt = (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.supersede")
        .one()
    )
    assert receipt.status_event_id == supersede_event.event_id
    assert receipt.subject_id == original["snapshot_id"]
    assert receipt.actor_user_id == "buyer-admin@local"
    assert receipt.actor_company_id == 1
    assert receipt.input_payload_schema_version == "rollup_supersede_input_payload.v1"
    assert receipt.result_payload_schema_version == "rollup_supersede_result_payload.v1"
    assert receipt.outcome == "ALLOW"


def test_supersede_route_rejects_non_published_replacement():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    replacement = create_approved_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{original['snapshot_id']}/supersede",
            json={
                "changed_at": "2026-06-02T15:00:00",
                "replacement_snapshot_id": replacement["snapshot_id"],
                "reason": "Replacement package corrects supplier activity data",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "replacement rollup snapshot" in response.json()["detail"]
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == original["snapshot_id"]).one()
    assert row.status == "PUBLISHED"
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.supersede")
        .count()
        == 0
    )
    assert_command_guard_decision_attempt(
        session,
        action="rollup_snapshot.supersede",
        snapshot_id=original["snapshot_id"],
        deny_reason="replacement_snapshot_not_publishable",
        request_path=f"/api/rollup-snapshots/{original['snapshot_id']}/supersede",
    )


def test_supersede_route_rejects_missing_replacement():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{original['snapshot_id']}/supersede",
            json={
                "changed_at": "2026-06-02T15:00:00",
                "replacement_snapshot_id": "RS-9999",
                "reason": "Replacement package corrects supplier activity data",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "replacement rollup snapshot not found" in response.json()["detail"]


def test_supersede_route_rejects_blank_reason():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    replacement = create_published_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{original['snapshot_id']}/supersede",
            json={
                "changed_at": "2026-06-02T15:00:00",
                "replacement_snapshot_id": replacement["snapshot_id"],
                "reason": " ",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


def test_supersede_route_rejects_supplier_tier_user():
    session = make_session()
    product, _child = create_product_tree_with_accepted_emissions(session)
    original = create_published_rollup_snapshot(session, product.product_id)
    replacement = create_published_rollup_snapshot(session, product.product_id)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/rollup-snapshots/{original['snapshot_id']}/supersede",
            json={
                "changed_at": "2026-06-02T15:00:00",
                "replacement_snapshot_id": replacement["snapshot_id"],
                "reason": "Replacement package corrects supplier activity data",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == original["snapshot_id"]).one()
    assert row.status == "PUBLISHED"
    assert (
        session.query(db_models.DecisionReceipt)
        .filter(db_models.DecisionReceipt.action == "rollup_snapshot.supersede")
        .count()
        == 0
    )
    assert_authz_decision_attempt(
        session,
        action="rollup_snapshot.supersede",
        snapshot_id=original["snapshot_id"],
        request_path=f"/api/rollup-snapshots/{original['snapshot_id']}/supersede",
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
    session.add_all(
        [
            make_accepted_emission(
                accepted_emission_id="AE-0001",
                submission=parent_submission,
                value_tco2eq=5.0,
            ),
            make_accepted_emission(
                accepted_emission_id="AE-0002",
                submission=child_submission,
                value_tco2eq=2.0,
            ),
        ]
    )
    session.commit()
    return product, child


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


def assert_runtime_id(value: str, prefix: str) -> None:
    assert re.fullmatch(rf"{prefix}-[0-9a-f]{{16}}", value)


def assert_authz_decision_attempt(session, *, action: str, snapshot_id: str, request_path: str) -> None:
    attempt = session.query(db_models.DecisionAttempt).one()
    assert_runtime_id(attempt.decision_attempt_id, "DA")
    assert attempt.action == action
    assert attempt.subject_type == "RollupSnapshot"
    assert attempt.subject_id == snapshot_id
    assert attempt.actor_user_id == "supplier-admin@local"
    assert attempt.actor_company_id == 2
    assert attempt.outcome == "DENY"
    assert attempt.deny_stage == "AUTHZ"
    assert attempt.deny_reason == "missing_required_action"
    assert attempt.request_path == request_path
    assert attempt.request_method == "POST"


def assert_command_guard_decision_attempt(
    session,
    *,
    action: str,
    snapshot_id: str,
    deny_reason: str,
    request_path: str,
) -> None:
    attempt = session.query(db_models.DecisionAttempt).one()
    assert_runtime_id(attempt.decision_attempt_id, "DA")
    assert attempt.action == action
    assert attempt.subject_type == "RollupSnapshot"
    assert attempt.subject_id == snapshot_id
    assert attempt.actor_user_id == "buyer-admin@local"
    assert attempt.actor_company_id == 1
    assert attempt.outcome == "DENY"
    assert attempt.deny_stage == "COMMAND_GUARD"
    assert attempt.deny_reason == deny_reason
    assert attempt.request_path == request_path
    assert attempt.request_method == "POST"


def fake_buyer_user():
    class Company:
        tier_level = 0

    class User:
        email = "buyer-admin@local"
        company_id = 1
        company = Company()

    return User()


def fake_supplier_user():
    class Company:
        tier_level = 1

    class User:
        email = "supplier-admin@local"
        company_id = 2
        company = Company()

    return User()
