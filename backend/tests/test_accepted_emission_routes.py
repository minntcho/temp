from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base, get_db
from database.models import AcceptedEmission, ActivityData, Submission
from main import app
from routes import accepted_emissions
from routes.auth import get_current_user
from services.analysis_runtime_service import AnalysisRuntimeService
from services.governance_service import GovernanceService
from services.review_queue_service import ReviewQueueService


def test_get_accepted_emission_eligibility_for_reviewed_submission():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/accepted-emissions/submissions/{submission.sub_id}/eligibility")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["submission_id"] == submission.sub_id
    assert payload["data"]["eligible"] is True
    assert payload["data"]["reason"] == "eligible_for_accepted_emission"
    assert payload["data"]["target_authority"] == "AcceptedEmission"
    assert session.query(AcceptedEmission).count() == 0


def test_promote_submission_to_accepted_emission_uses_authenticated_user():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={
                "accepted_at": "2026-06-02T12:00:00",
                "accepted_by": "payload-spoof@local",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "success"
    assert_runtime_id(payload["data"]["accepted_emission_id"], "AE")
    assert payload["data"]["sub_id"] == submission.sub_id
    assert payload["data"]["accepted_by"] == "buyer-admin@local"
    assert payload["data"]["accepted_at"] == "2026-06-02T12:00:00"

    row = session.query(AcceptedEmission).one()
    assert row.accepted_emission_id == payload["data"]["accepted_emission_id"]
    assert row.accepted_by == "buyer-admin@local"
    assert row.accepted_at == "2026-06-02T12:00:00"


def test_promote_submission_accepts_bare_post_with_server_timestamp(monkeypatch):
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    monkeypatch.setattr(accepted_emissions, "utc_timestamp", lambda: "2026-06-02T12:34:56")
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(f"/api/accepted-emissions/from-submission/{submission.sub_id}")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "success"
    assert_runtime_id(payload["data"]["accepted_emission_id"], "AE")
    assert payload["data"]["sub_id"] == submission.sub_id
    assert payload["data"]["accepted_by"] == "buyer-admin@local"
    assert payload["data"]["accepted_at"] == "2026-06-02T12:34:56"

    row = session.query(AcceptedEmission).one()
    assert row.accepted_emission_id == payload["data"]["accepted_emission_id"]
    assert row.accepted_by == "buyer-admin@local"
    assert row.accepted_at == "2026-06-02T12:34:56"


def test_promote_submission_returns_conflict_for_duplicate_promotion():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        first_response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={"accepted_at": "2026-06-02T12:00:00"},
        )
        second_response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={"accepted_at": "2026-06-02T12:05:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert "already has accepted emission" in second_response.json()["detail"]
    assert session.query(AcceptedEmission).count() == 1


def test_promote_submission_returns_conflict_when_not_eligible():
    session = make_session()
    submission = Submission(
        company_id=101,
        product_id=501,
        reporting_month="2026-06",
        workflow_status="ACCEPTED",
        total_tco2eq=42.0,
    )
    session.add(submission)
    session.commit()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={"accepted_at": "2026-06-02T12:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "missing_analysis_review_trace" in response.json()["detail"]
    assert session.query(AcceptedEmission).count() == 0


def test_get_accepted_emission_eligibility_returns_not_found_for_missing_submission():
    session = make_session()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get("/api/accepted-emissions/submissions/404/eligibility")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "submission not found" in response.json()["detail"]


def test_get_accepted_emission_eligibility_rejects_supplier_tier_user():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/accepted-emissions/submissions/{submission.sub_id}/eligibility")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403


def test_promote_submission_rejects_supplier_tier_user():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={"accepted_at": "2026-06-02T12:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    assert session.query(AcceptedEmission).count() == 0


def create_pcf_runtime_submission(session):
    payload = {
        "reporting_month": "2026-06",
        "rawInputMaterial": "mystery laminate",
        "totalFactoryPower": 12000,
        "targetLineOutput": 275,
    }
    submission = Submission(
        company_id=101,
        product_id=501,
        reporting_month="2026-06",
        workflow_status="SUBMITTED",
        total_tco2eq=42.0,
    )
    session.add(submission)
    session.flush()

    activity = ActivityData(
        sub_id=submission.sub_id,
        raw_input=payload["rawInputMaterial"],
        normalized_material="UNKNOWN",
        raw_input_data=payload["targetLineOutput"],
        total_power=payload["totalFactoryPower"],
    )
    session.add(activity)
    session.flush()

    review_items = ReviewQueueService.build_mock_review_items(payload)
    AnalysisRuntimeService.create_for_pcf_submission(
        session,
        submission=submission,
        activity=activity,
        payload=payload,
        review_items=review_items,
    )
    ReviewQueueService.create_review_logs(
        session,
        submission.sub_id,
        review_items=review_items,
    )
    session.commit()
    session.refresh(submission)
    return submission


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


def fake_buyer_user():
    return SimpleNamespace(
        email="buyer-admin@local",
        company_id=1,
        company=SimpleNamespace(tier_level=0),
    )


def fake_supplier_user():
    return SimpleNamespace(
        email="supplier@local",
        company_id=2,
        company=SimpleNamespace(tier_level=1),
    )
