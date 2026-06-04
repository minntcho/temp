"""Object-scope authorization for GET /api/governance/verify/{id}.

The endpoint is reachable by *any* assigned principal, so without a per-record
ownership check a tier-1/2 supplier could read another company's submission
integrity (tamper status, hashes, workflow state) by enumerating ids — an IDOR.
The route scopes the lookup through ``scope_company_owned_query_v1`` so tier-0
sees all, everyone else only their own company, and denial returns a 404
indistinguishable from a missing record.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database.connection import Base, get_db
from database.models import ActivityData, Submission
from main import app
from routes.auth import get_current_user
from services.analysis_runtime_service import AnalysisRuntimeService
from services.governance_service import GovernanceService
from services.review_queue_service import ReviewQueueService

OWNER_COMPANY_ID = 101


def _make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def _seed_approved_submission(session, *, company_id=OWNER_COMPANY_ID):
    payload = {
        "reporting_month": "2026-06",
        "rawInputMaterial": "mystery laminate",
        "totalFactoryPower": 12000,
        "targetLineOutput": 275,
    }
    submission = Submission(
        company_id=company_id,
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

    GovernanceService.approve_submission(session, submission.sub_id, reviewer_id="buyer-admin@local")
    session.refresh(submission)
    return submission


def _user(*, company_id, tier_level, email):
    return SimpleNamespace(
        email=email,
        company_id=company_id,
        company=SimpleNamespace(tier_level=tier_level),
    )


def _verify(session, principal, submission_id):
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = lambda: principal
    client = TestClient(app)
    try:
        return client.get(f"/api/governance/verify/{submission_id}")
    finally:
        app.dependency_overrides.clear()


def test_verify_blocks_cross_company_supplier():
    session = _make_session()
    submission = _seed_approved_submission(session)
    other_supplier = _user(company_id=202, tier_level=1, email="supplier@other")

    response = _verify(session, other_supplier, submission.sub_id)

    # 404 (not 403) so the supplier cannot tell our submission from a missing one.
    assert response.status_code == 404
    assert response.json()["detail"] == "Submission or Audit Trail missing"


def test_verify_allows_tier0_buyer():
    session = _make_session()
    submission = _seed_approved_submission(session)
    buyer = _user(company_id=1, tier_level=0, email="buyer-admin@local")

    response = _verify(session, buyer, submission.sub_id)

    assert response.status_code == 200
    payload = response.json()
    assert payload["sub_id"] == submission.sub_id
    assert payload["is_tampered"] is False


def test_verify_allows_owning_company_supplier():
    session = _make_session()
    submission = _seed_approved_submission(session)
    owner = _user(company_id=OWNER_COMPANY_ID, tier_level=1, email="supplier@own")

    response = _verify(session, owner, submission.sub_id)

    assert response.status_code == 200
    assert response.json()["sub_id"] == submission.sub_id
