from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database.connection import Base, get_db
from main import app
from routes.auth import get_current_user
from security.authz import Action, require_action
from security.principal import PENDING_PRINCIPAL_TIER


def _principal(tier_level: int):
    return SimpleNamespace(
        email=f"tier{tier_level}@local",
        company_id=tier_level + 1,
        company=SimpleNamespace(tier_level=tier_level),
    )


def _resolve(action: Action, tier_level: int):
    """Invoke the require_action dependency directly with a fake principal."""
    dependency = require_action(action)
    return dependency(current_user=_principal(tier_level))


# --- action representation contract (authority-contracts.md §1.4.1) ---

def test_action_value_is_dotted_lowercase_string():
    assert Action.ROLLUP_SNAPSHOT_PUBLISH.value == "rollup_snapshot.publish"
    assert Action.ROLLUP_SNAPSHOT_DECISION_RECEIPT_READ.value == "rollup_snapshot.decision_receipt.read"
    assert Action.ROLLUP_SNAPSHOT_DECISION_ATTEMPT_READ.value == "rollup_snapshot.decision_attempt.read"
    assert Action.ROLLUP_SNAPSHOT_DECISION_EVIDENCE_READ.value == "rollup_snapshot.decision_evidence.read"
    assert Action.GOVERNANCE_INTEGRITY_VERIFY.value == "governance.integrity.verify"
    # members are real str instances so they serialize to the dotted value
    assert isinstance(Action.ROLLUP_SNAPSHOT_PUBLISH, str)


# --- v1 policy is a behavior-preserving snapshot of the old tier gates ---

def test_tier0_default_action_allows_tier0_and_blocks_others():
    assert _resolve(Action.ROLLUP_SNAPSHOT_PUBLISH, 0).company.tier_level == 0
    assert _resolve(Action.ROLLUP_SNAPSHOT_DECISION_RECEIPT_READ, 0).company.tier_level == 0
    assert _resolve(Action.ROLLUP_SNAPSHOT_DECISION_ATTEMPT_READ, 0).company.tier_level == 0
    assert _resolve(Action.ROLLUP_SNAPSHOT_DECISION_EVIDENCE_READ, 0).company.tier_level == 0
    for blocked_tier in (1, 2):
        with pytest.raises(HTTPException) as exc:
            _resolve(Action.ROLLUP_SNAPSHOT_PUBLISH, blocked_tier)
        assert exc.value.status_code == 403
        with pytest.raises(HTTPException) as exc:
            _resolve(Action.ROLLUP_SNAPSHOT_DECISION_RECEIPT_READ, blocked_tier)
        assert exc.value.status_code == 403
        with pytest.raises(HTTPException) as exc:
            _resolve(Action.ROLLUP_SNAPSHOT_DECISION_ATTEMPT_READ, blocked_tier)
        assert exc.value.status_code == 403
        with pytest.raises(HTTPException) as exc:
            _resolve(Action.ROLLUP_SNAPSHOT_DECISION_EVIDENCE_READ, blocked_tier)
        assert exc.value.status_code == 403


def test_pcf_submit_allows_supplier_tiers_and_blocks_tier0():
    for allowed_tier in (1, 2):
        assert _resolve(Action.PCF_SUBMISSION_SUBMIT, allowed_tier).company.tier_level == allowed_tier
    for blocked_tier in (PENDING_PRINCIPAL_TIER, 0):
        with pytest.raises(HTTPException) as exc:
            _resolve(Action.PCF_SUBMISSION_SUBMIT, blocked_tier)
        assert exc.value.status_code == 403


def test_any_assigned_actions_block_pending_principals():
    assigned_actions = [
        Action.PCF_STATUS_READ,
        Action.PCF_DASHBOARD_READ,
        Action.PCF_ROLLUP_READ,
        Action.GOVERNANCE_INTEGRITY_VERIFY,
    ]
    for action in assigned_actions:
        with pytest.raises(HTTPException) as exc:
            _resolve(action, PENDING_PRINCIPAL_TIER)
        assert exc.value.status_code == 403


def test_integrity_verify_allows_any_assigned_tier():
    for tier in (0, 1, 2):
        assert _resolve(Action.GOVERNANCE_INTEGRITY_VERIFY, tier).company.tier_level == tier


# --- the one intentional behavior change in PR2: /verify now requires auth ---

def _make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_verify_endpoint_rejects_anonymous_request():
    session = _make_session()
    app.dependency_overrides[get_db] = lambda: session
    # NOTE: get_current_user is intentionally NOT overridden, so the real
    # OAuth2 bearer guard runs and an unauthenticated request is rejected.
    client = TestClient(app)
    try:
        response = client.get("/api/governance/verify/1")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401


def test_verify_endpoint_allows_authenticated_principal():
    session = _make_session()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = lambda: _principal(1)
    client = TestClient(app)
    try:
        response = client.get("/api/governance/verify/1")
    finally:
        app.dependency_overrides.clear()

    # auth/authz pass (any assigned tier); 404 because the submission is absent
    assert response.status_code != 401
    assert response.status_code != 403
    assert response.status_code == 404
