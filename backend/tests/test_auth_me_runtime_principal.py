from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database.connection import Base, get_db
from database.models import Company, Role, User
from main import app
from security.principal import PENDING_PRINCIPAL_TIER
from services.auth_service import ALGORITHM, SECRET_KEY, AuthService


def _make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def _client(session):
    app.dependency_overrides[get_db] = lambda: session
    return TestClient(app)


def _seed_user(session, *, email: str, tier_level: int, role_name: str | None = None):
    company = Company(company_name=f"{email} Co", tier_level=tier_level)
    session.add(company)
    session.flush()

    role_id = None
    if role_name:
        role = Role(role_name=role_name)
        session.add(role)
        session.flush()
        role_id = role.role_id

    user = User(
        email=email,
        hashed_password=AuthService.get_password_hash("password123"),
        company_id=company.company_id,
        role_id=role_id,
        is_active=True,
    )
    session.add(user)
    session.commit()
    return user


def _login(client, email: str) -> str:
    response = client.post(
        "/api/auth/login",
        data={"username": email, "password": "password123"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_login_token_is_slim_transport_principal():
    session = _make_session()
    user = _seed_user(session, email="buyer@lges.com", tier_level=0)
    client = _client(session)
    try:
        token = _login(client, "buyer@lges.com")
    finally:
        app.dependency_overrides.clear()

    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == user.email
    assert payload["company_id"] == user.company_id
    assert payload["principal_version"] == 1
    assert "tier_level" not in payload


def test_auth_me_returns_authoritative_runtime_principal_and_capabilities():
    session = _make_session()
    user = _seed_user(
        session,
        email="buyer-admin@lges.com",
        tier_level=0,
        role_name="buyer_admin",
    )
    client = _client(session)
    try:
        token = _login(client, "buyer-admin@lges.com")
        response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user"] == {"user_id": user.user_id, "email": user.email}
    assert body["company"] == {"company_id": user.company_id, "name": user.company.company_name}
    assert body["supply_chain_tier"] == 0
    assert body["roles"] == ["buyer_admin"]
    assert "governance.submission.approve" in body["capabilities"]
    assert "rollup_snapshot.publish" in body["capabilities"]
    assert "pcf_submission.submit" not in body["capabilities"]
    assert all(not capability.startswith("Action.") for capability in body["capabilities"])


def test_auth_me_pending_principal_has_no_capabilities():
    session = _make_session()
    _seed_user(session, email="pending@newco.com", tier_level=PENDING_PRINCIPAL_TIER)
    client = _client(session)
    try:
        token = _login(client, "pending@newco.com")
        response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["supply_chain_tier"] == PENDING_PRINCIPAL_TIER
    assert body["roles"] == []
    assert body["capabilities"] == []


def test_auth_me_rejects_anonymous_request():
    session = _make_session()
    client = _client(session)
    try:
        response = client.get("/api/auth/me")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401
