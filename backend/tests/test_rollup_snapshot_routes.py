from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base, get_db
from database.models import AcceptedEmission, Product, ProductStructure, RollupSnapshot, RollupSnapshotItem, Submission
from main import app
from routes.auth import get_current_user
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
    assert payload["data"]["snapshot_id"] == "RS-0001"
    assert payload["data"]["product_id"] == product.product_id
    assert payload["data"]["reporting_period"] == "2026-06"
    assert payload["data"]["total_tco2eq"] == 25.0
    assert payload["data"]["item_count"] == 2
    assert payload["data"]["created_by"] == "buyer-admin@local"

    snapshot = session.query(RollupSnapshot).one()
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
    assert payload["data"]["snapshot_id"] == "RS-0001"
    assert payload["data"]["status"] == "READY_FOR_REVIEW"
    assert payload["data"]["status_changed_by"] == "buyer-admin@local"
    assert payload["data"]["status_changed_at"] == "2026-06-02T11:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0001").one()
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
    assert payload["data"]["snapshot_id"] == "RS-0001"
    assert payload["data"]["status"] == "APPROVED"
    assert payload["data"]["status_changed_by"] == "buyer-admin@local"
    assert payload["data"]["status_changed_at"] == "2026-06-02T12:00:00"

    row = session.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == "RS-0001").one()
    assert row.status == "APPROVED"
    assert row.status_changed_by == "buyer-admin@local"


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
