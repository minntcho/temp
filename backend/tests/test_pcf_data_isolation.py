from __future__ import annotations

from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database.connection import Base, get_db
from database.models import AcceptedEmission, Product, Submission
from routes.auth import get_current_user
from routes.pcf import router


def test_supplier_dashboard_only_returns_own_company_submissions():
    session = make_session()
    own_submission = make_submission(company_id=101)
    other_submission = make_submission(company_id=202)
    session.add_all([own_submission, other_submission])
    session.commit()
    client = make_client(session, principal(company_id=101, tier_level=1))

    response = client.get("/api/pcf/dashboard")

    assert response.status_code == 200
    assert [item["sub_id"] for item in response.json()] == [own_submission.sub_id]


def test_tier0_dashboard_returns_all_company_submissions():
    session = make_session()
    first_submission = make_submission(company_id=101)
    second_submission = make_submission(company_id=202)
    session.add_all([first_submission, second_submission])
    session.commit()
    client = make_client(session, principal(company_id=1, tier_level=0))

    response = client.get("/api/pcf/dashboard")

    assert response.status_code == 200
    assert {item["sub_id"] for item in response.json()} == {
        first_submission.sub_id,
        second_submission.sub_id,
    }


def test_supplier_rollup_cannot_read_another_company_product():
    session = make_session()
    own_product = Product(product_name="Supplier A Pack", company_id=101)
    other_product = Product(product_name="Supplier B Pack", company_id=202)
    session.add_all([own_product, other_product])
    session.flush()
    own_submission = make_submission(company_id=101, product_id=own_product.product_id)
    other_submission = make_submission(company_id=202, product_id=other_product.product_id)
    session.add_all([own_submission, other_submission])
    session.flush()
    session.add_all(
        [
            make_accepted_emission("AE-OWN", own_submission, 11.0),
            make_accepted_emission("AE-OTHER", other_submission, 99.0),
        ]
    )
    session.commit()
    client = make_client(session, principal(company_id=101, tier_level=1))

    response = client.get(f"/api/pcf/rollup/{other_product.product_id}")

    assert response.status_code == 404


def test_tier0_rollup_can_read_another_company_product():
    session = make_session()
    other_product = Product(product_name="Supplier B Pack", company_id=202)
    session.add(other_product)
    session.flush()
    other_submission = make_submission(company_id=202, product_id=other_product.product_id)
    session.add(other_submission)
    session.flush()
    session.add(make_accepted_emission("AE-OTHER", other_submission, 99.0))
    session.commit()
    client = make_client(session, principal(company_id=1, tier_level=0))

    response = client.get(f"/api/pcf/rollup/{other_product.product_id}")

    assert response.status_code == 200
    assert response.json()["total_rollup_tco2eq"] == 99.0


def make_client(session, current_user) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = lambda: current_user
    return TestClient(app)


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def make_submission(*, company_id: int, product_id: int | None = None) -> Submission:
    return Submission(
        company_id=company_id,
        product_id=product_id,
        reporting_month="2026-06",
        workflow_status="SUBMITTED",
        dqr_level="High",
        total_tco2eq=1.0,
        is_proxy=False,
    )


def make_accepted_emission(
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


def principal(*, company_id: int, tier_level: int):
    return SimpleNamespace(
        email=f"tier{tier_level}-{company_id}@local",
        company_id=company_id,
        company=SimpleNamespace(tier_level=tier_level),
    )
