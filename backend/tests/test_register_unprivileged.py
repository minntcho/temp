from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database.connection import Base, get_db
from database.models import Company, User
from main import app
from routes.auth import SELF_REGISTERED_DEFAULT_TIER
from services.auth_service import AuthService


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


def test_register_creates_unprivileged_company_and_ignores_client_tier():
    session = _make_session()
    client = _client(session)
    try:
        # a client-asserted tier_level must have no effect (field is gone)
        response = client.post(
            "/api/auth/register",
            json={
                "email": "new@supplier.com",
                "password": "password123",
                "company_name": "Brand New Supplier",
                "tier_level": 0,
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    company = session.query(Company).filter(Company.company_name == "Brand New Supplier").one()
    assert company.tier_level == SELF_REGISTERED_DEFAULT_TIER
    assert company.tier_level != 0
    user = session.query(User).filter(User.email == "new@supplier.com").one()
    assert user.company_id == company.company_id
    assert user.role_id is None


def test_register_rejects_joining_existing_company():
    session = _make_session()
    session.add(Company(company_name="LG Energy Solution", tier_level=0))
    session.commit()
    client = _client(session)
    try:
        response = client.post(
            "/api/auth/register",
            json={
                "email": "intruder@x.com",
                "password": "password123",
                "company_name": "LG Energy Solution",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "Company already exists" in response.json()["detail"]
    assert session.query(User).filter(User.email == "intruder@x.com").first() is None
    # the privileged company is untouched
    assert session.query(Company).filter(Company.company_name == "LG Energy Solution").count() == 1


def test_register_rejects_duplicate_email():
    session = _make_session()
    existing_company = Company(company_name="Co A", tier_level=2)
    session.add(existing_company)
    session.flush()
    session.add(
        User(
            email="dup@x.com",
            hashed_password=AuthService.get_password_hash("password123"),
            company_id=existing_company.company_id,
            is_active=True,
        )
    )
    session.commit()
    client = _client(session)
    try:
        response = client.post(
            "/api/auth/register",
            json={
                "email": "dup@x.com",
                "password": "password123",
                "company_name": "Brand New Co",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"
    # no orphan company created for the rejected registration
    assert session.query(Company).filter(Company.company_name == "Brand New Co").first() is None
