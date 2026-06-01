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
from database.models import Product, ProductStructure, Submission
from routes.auth import get_current_user
from routes.pcf import router


def test_rollup_route_labels_accepted_submission_totals_as_legacy_fallback():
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
    session.add_all(
        [
            Submission(
                product_id=product.product_id,
                reporting_month="2026-06",
                total_tco2eq=5.0,
                workflow_status="ACCEPTED",
            ),
            Submission(
                product_id=child.product_id,
                reporting_month="2026-06",
                total_tco2eq=2.0,
                workflow_status="ACCEPTED",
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
    assert payload["rollup_authority"] == "legacy_fallback"
    assert payload["rollup_source"] == "legacy_submission_total_tco2eq"
    assert payload["rollup_source_filter"] == "Submission.workflow_status == ACCEPTED"
    assert payload["target_authority"] == "AcceptedEmission"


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
