from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base, get_db
from database.models import AcceptedEmission, Product, ProductStructure, Submission
from routes.auth import get_current_user
from routes.pcf import router


def test_rollup_route_reads_accepted_emissions_instead_of_submission_totals():
    session = make_session()
    product = Product(product_name="Battery Pack")
    child = Product(product_name="Cell")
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
        product_id=product.product_id,
        reporting_month="2026-06",
        total_tco2eq=500.0,
        workflow_status="ACCEPTED",
    )
    child_submission = Submission(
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
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_user
    client = TestClient(app)

    response = client.get(f"/api/pcf/rollup/{product.product_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_rollup_tco2eq"] == 25.0
    assert payload["rollup_authority"] == "accepted_emission"
    assert payload["rollup_source"] == "accepted_emissions"
    assert payload["rollup_source_filter"] == "AcceptedEmission.lifecycle_status == CREATED"
    assert payload["target_authority"] == "RollupSnapshot"


def test_rollup_route_does_not_fallback_to_accepted_submission_without_accepted_emission():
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
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_user
    client = TestClient(app)

    response = client.get(f"/api/pcf/rollup/{product.product_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_rollup_tco2eq"] == 0.0
    assert payload["rollup_authority"] == "accepted_emission"
    assert payload["rollup_source"] == "accepted_emissions"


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


def fake_user():
    class Company:
        tier_level = 0

    class User:
        company_id = 1
        company = Company()

    return User()
