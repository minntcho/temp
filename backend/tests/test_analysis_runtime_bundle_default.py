from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database.connection import Base
from database.models import (
    AnalysisReviewEvent,
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
)
from routes import analysis_runs as analysis_runs_route
from routes.analysis_runs import router
from routes.auth import get_current_user


def test_analysis_runtime_write_service_defaults_to_runtime_bundle(monkeypatch):
    clear_analysis_bundle_env(monkeypatch)

    session = make_session()
    monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
    service_iter = analysis_runs_route.get_analysis_write_service()
    try:
        service = next(service_iter)
        assert service.bundle_id == "pcf_runtime"
    finally:
        service_iter.close()


def test_analysis_runtime_read_service_defaults_to_runtime_bundle(monkeypatch):
    clear_analysis_bundle_env(monkeypatch)

    session = make_session()
    monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
    service_iter = analysis_runs_route.get_analysis_read_service()
    try:
        service = next(service_iter)
        assert service.bundle_id == "pcf_runtime"
    finally:
        service_iter.close()


def test_analysis_runs_route_reads_runtime_bundle_without_env(monkeypatch):
    clear_analysis_bundle_env(monkeypatch)

    session = make_session()
    seed_analysis_run(session, bundle_id="pcf_runtime", analysis_run_id="AR-PCF")
    seed_analysis_run(session, bundle_id="synthetic_seed_1", analysis_run_id="AR-SYN")
    monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)

    client = make_analysis_client()

    response = client.get("/api/analysis-runs")

    assert response.status_code == 200
    assert [item["analysis_run_id"] for item in response.json()["items"]] == ["AR-PCF"]


def test_analysis_runs_route_respects_legacy_db_bundle_override(monkeypatch):
    monkeypatch.delenv("ANALYSIS_RUNTIME_BUNDLE_ID", raising=False)
    monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "synthetic_seed_1")

    session = make_session()
    seed_analysis_run(session, bundle_id="pcf_runtime", analysis_run_id="AR-PCF")
    seed_analysis_run(session, bundle_id="synthetic_seed_1", analysis_run_id="AR-SYN")
    monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)

    client = make_analysis_client()

    response = client.get("/api/analysis-runs")

    assert response.status_code == 200
    assert [item["analysis_run_id"] for item in response.json()["items"]] == ["AR-SYN"]


def test_analysis_review_event_route_writes_to_runtime_bundle_without_env(monkeypatch):
    clear_analysis_bundle_env(monkeypatch)

    session = make_session()
    seed_runtime_review_item(session)
    monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = fake_tier0_user
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post(
        "/api/analysis-runs/AR-PCF/review-queue/RQ-PCF/review-events",
        json={
            "reviewer_id": "payload-user@local",
            "action": "REQUEST_EVIDENCE",
            "review_status": "NEEDS_EVIDENCE",
            "resolution_status": "RFI_PENDING",
            "review_reason": "unit_conflict",
            "comment": "request supplier evidence",
            "created_at": "2026-06-04T10:00:00",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["reviewer_id"] == "admin@local"
    stored = session.query(AnalysisReviewEvent).filter_by(
        analysis_run_id="AR-PCF",
        queue_item_id="RQ-PCF",
    ).one()
    assert stored.synthetic_bundle_id == "pcf_runtime"


def clear_analysis_bundle_env(monkeypatch):
    monkeypatch.delenv("ANALYSIS_RUNTIME_BUNDLE_ID", raising=False)
    monkeypatch.delenv("ANALYSIS_DB_BUNDLE_ID", raising=False)


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def make_analysis_client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = fake_tier0_user
    return TestClient(app, raise_server_exceptions=False)


def seed_analysis_run(session, *, bundle_id: str, analysis_run_id: str) -> None:
    created_at = "2026-06-04T09:59:00"
    session.add(
        AnalysisRun(
            synthetic_bundle_id=bundle_id,
            analysis_run_id=analysis_run_id,
            artifact_run_id=f"{analysis_run_id}-artifact",
            profile_name="pcf_submission",
            input_source="pcf_calculate",
            started_at=created_at,
            finished_at=created_at,
            status="COMPLETED",
        )
    )
    session.commit()


def seed_runtime_review_item(session) -> None:
    created_at = "2026-06-04T09:59:00"
    session.add(
        AnalysisRun(
            synthetic_bundle_id="pcf_runtime",
            analysis_run_id="AR-PCF",
            artifact_run_id="pcf-submission-1",
            profile_name="pcf_submission",
            input_source="pcf_calculate",
            started_at=created_at,
            finished_at=created_at,
            status="COMPLETED",
        )
    )
    session.add(
        InitialAnalysisResult(
            synthetic_bundle_id="pcf_runtime",
            initial_result_id="IAR-PCF",
            analysis_run_id="AR-PCF",
            target_type="activity_data",
            target_id="ACT-1:total_power",
            raw_value="12000",
            normalized_value="12000",
            metric="total_power",
            auto_status="REVIEW_REQUIRED",
            score=0.5,
            severity="MEDIUM",
            reason_code="unit_conflict",
            proxy_used=False,
            proxy_value=None,
            proxy_reason=None,
            created_at=created_at,
        )
    )
    session.add(
        AnalysisReviewQueueItem(
            synthetic_bundle_id="pcf_runtime",
            queue_item_id="RQ-PCF",
            analysis_run_id="AR-PCF",
            initial_result_id="IAR-PCF",
            target_type="activity_data",
            target_id="ACT-1:total_power",
            item_type="ANOMALY_REVIEW",
            auto_status="REVIEW_REQUIRED",
            review_status="UNREVIEWED",
            resolution_status="OPEN",
            assigned_to=None,
            created_at=created_at,
        )
    )
    session.commit()


def fake_tier0_user():
    return SimpleNamespace(
        email="admin@local",
        company_id=1,
        company=SimpleNamespace(tier_level=0),
    )
