from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from database.models import AnalysisAppliedResult, AnalysisReviewEvent
from routes.auth import get_current_user
from routes import analysis_runs as analysis_runs_route
from routes.analysis_runs import (
    get_analysis_artifact_service,
    replay_router,
    router,
)
from services.analysis_artifact_importer import import_analysis_artifact_bundle
from services.analysis_artifact_service import AnalysisArtifactService
from services.analysis_db_service import AnalysisDbReadService
from tools.synthetic_data.generator import generate_db_seed_run


def clear_analysis_authority_env(monkeypatch):
    monkeypatch.delenv("ANALYSIS_ACCESS_MODE", raising=False)
    monkeypatch.delenv("ANALYSIS_READ_SOURCE", raising=False)
    monkeypatch.delenv("ANALYSIS_ARTIFACT_WRITE_MODE", raising=False)
    monkeypatch.delenv("ANALYSIS_DB_BUNDLE_ID", raising=False)


def test_lists_analysis_run_artifacts():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))

        service = AnalysisArtifactService(run_dir)

        assert service.list_runs() == [
            {
                "analysis_run_id": "AR-0001",
                "artifact_run_id": "anomaly_mvp_v1_seed_1",
                "profile_name": "anomaly_mvp_v1",
                "input_source": "evaluation",
                "started_at": "2026-05-29T10:00:00",
                "finished_at": "2026-05-29T10:00:03",
                "status": "COMPLETED",
            }
        ]


def test_lists_initial_results_and_review_queue_for_run():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))

        service = AnalysisArtifactService(run_dir)
        initial_results = service.list_initial_results("AR-0001")
        review_items = service.list_review_queue_items("AR-0001")

        assert len(initial_results) == 4
        assert {row["analysis_run_id"] for row in initial_results} == {"AR-0001"}
        assert {row["reason_code"] for row in initial_results} == {
            "intensity_spike",
            "gradual_drift",
            "unit_error",
            "missing_amount",
        }

        proxy_result = next(row for row in initial_results if row["proxy_used"] == "true")
        assert proxy_result["target_type"] == "field_value"
        assert proxy_result["target_id"] == "ACT-9203.total_power"
        assert proxy_result["proxy_value"] == "12400"

        assert len(review_items) == 4
        assert {row["analysis_run_id"] for row in review_items} == {"AR-0001"}
        assert {row["review_status"] for row in review_items} == {"UNREVIEWED"}
        assert {row["resolution_status"] for row in review_items} == {"OPEN"}
        assert "PROXY_REVIEW" in {row["item_type"] for row in review_items}


def test_missing_analysis_run_raises_key_error():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))

        service = AnalysisArtifactService(run_dir)

        try:
            service.list_review_queue_items("AR-NOPE")
        except KeyError as exc:
            assert "AR-NOPE" in str(exc)
        else:
            raise AssertionError("expected missing analysis run to raise KeyError")


def test_appends_review_events_without_mutating_auto_analysis_results():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        service = AnalysisArtifactService(run_dir)

        assert service.list_review_events("AR-0001", "RQ-0001") == []

        event = service.append_review_event(
            analysis_run_id="AR-0001",
            queue_item_id="RQ-0001",
            event={
                "reviewer_id": "admin@local",
                "action": "CONFIRM",
                "review_status": "HUMAN_CONFIRMED",
                "resolution_status": "OPEN",
                "review_reason": "unexplained_intensity_spike",
                "comment": "not explained by production change",
                "created_at": "2026-05-29T10:15:00",
            },
        )

        assert event == {
            "review_event_id": "REV-0001",
            "analysis_run_id": "AR-0001",
            "queue_item_id": "RQ-0001",
            "reviewer_id": "admin@local",
            "action": "CONFIRM",
            "review_status": "HUMAN_CONFIRMED",
            "resolution_status": "OPEN",
            "review_reason": "unexplained_intensity_spike",
            "comment": "not explained by production change",
            "created_at": "2026-05-29T10:15:00",
        }
        assert service.list_review_events("AR-0001", "RQ-0001") == [event]

        queue_item = next(row for row in service.list_review_queue_items("AR-0001") if row["queue_item_id"] == "RQ-0001")
        assert queue_item["auto_status"] == "AUTO_SUSPECTED"
        assert queue_item["review_status"] == "HUMAN_CONFIRMED"
        assert queue_item["resolution_status"] == "OPEN"

        initial_result = next(
            row
            for row in service.list_initial_results("AR-0001")
            if row["initial_result_id"] == queue_item["initial_result_id"]
        )
        assert initial_result["auto_status"] == "AUTO_SUSPECTED"
        assert initial_result["reason_code"] == "intensity_spike"


def test_latest_review_event_drives_projected_queue_status():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        service = AnalysisArtifactService(run_dir)

        service.append_review_event(
            analysis_run_id="AR-0001",
            queue_item_id="RQ-0003",
            event={
                "reviewer_id": "admin@local",
                "action": "REQUEST_EVIDENCE",
                "review_status": "NEEDS_EVIDENCE",
                "resolution_status": "RFI_PENDING",
                "review_reason": "unit_conflict",
                "comment": "unit conflict needs evidence",
                "created_at": "2026-05-29T10:20:00",
            },
        )
        service.append_review_event(
            analysis_run_id="AR-0001",
            queue_item_id="RQ-0003",
            event={
                "reviewer_id": "admin@local",
                "action": "DISMISS",
                "review_status": "HUMAN_DISMISSED",
                "resolution_status": "CLOSED",
                "review_reason": "known_unit_backfill",
                "comment": "resolved by source resubmission",
                "created_at": "2026-05-29T10:30:00",
            },
        )

        events = service.list_review_events("AR-0001", "RQ-0003")
        assert [event["review_event_id"] for event in events] == ["REV-0001", "REV-0002"]

        queue_item = next(row for row in service.list_review_queue_items("AR-0001") if row["queue_item_id"] == "RQ-0003")
        assert queue_item["review_status"] == "HUMAN_DISMISSED"
        assert queue_item["resolution_status"] == "CLOSED"


def test_appends_applied_result_and_builds_proxy_comparison_without_mutating_initial_result():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        service = AnalysisArtifactService(run_dir)

        service.append_review_event(
            analysis_run_id="AR-0001",
            queue_item_id="RQ-0004",
            event={
                "reviewer_id": "admin@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-05-29T10:17:00",
            },
        )

        applied = service.append_applied_result(
            analysis_run_id="AR-0001",
            queue_item_id="RQ-0004",
            result={
                "applied_value": "12400",
                "applied_unit": "kWh",
                "applied_policy": "ACCEPT_PROXY",
                "applied_by": "admin@local",
                "applied_at": "2026-05-29T10:18:00",
            },
        )

        assert applied == {
            "applied_id": "APP-0001",
            "analysis_run_id": "AR-0001",
            "queue_item_id": "RQ-0004",
            "initial_result_id": "IAR-0004",
            "applied_value": "12400",
            "applied_unit": "kWh",
            "applied_policy": "ACCEPT_PROXY",
            "applied_by": "admin@local",
            "applied_at": "2026-05-29T10:18:00",
        }

        comparison = service.get_review_queue_comparison("AR-0001", "RQ-0004")

        assert comparison["queue_item_id"] == "RQ-0004"
        assert comparison["raw_value"] == ""
        assert comparison["initial_value"] == "12400"
        assert comparison["initial_policy"] == "PROXY_USED"
        assert comparison["final_value"] == "12400"
        assert comparison["applied_policy"] == "ACCEPT_PROXY"
        assert comparison["review_status"] == "ACCEPTED_EXCEPTION"
        assert comparison["resolution_status"] == "RESOLVED"
        assert comparison["difference_type"] == "NO_VALUE_CHANGE"

        initial_result = next(
            row for row in service.list_initial_results("AR-0001") if row["initial_result_id"] == "IAR-0004"
        )
        assert initial_result["proxy_used"] == "true"
        assert initial_result["proxy_value"] == "12400"
        assert initial_result["auto_status"] == "AUTO_WATCH"


def test_comparison_reports_unresolved_when_review_waits_for_evidence_without_apply():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        service = AnalysisArtifactService(run_dir)

        service.append_review_event(
            analysis_run_id="AR-0001",
            queue_item_id="RQ-0003",
            event={
                "reviewer_id": "admin@local",
                "action": "REQUEST_EVIDENCE",
                "review_status": "NEEDS_EVIDENCE",
                "resolution_status": "RFI_PENDING",
                "review_reason": "unit_conflict",
                "comment": "unit conflict needs evidence",
                "created_at": "2026-05-29T10:20:00",
            },
        )

        comparison = service.get_review_queue_comparison("AR-0001", "RQ-0003")

        assert comparison["raw_value"] == "486172.0"
        assert comparison["initial_value"] == "486172.0"
        assert comparison["initial_policy"] == "AUTO_BLOCKED"
        assert comparison["final_value"] == ""
        assert comparison["applied_policy"] == ""
        assert comparison["review_status"] == "NEEDS_EVIDENCE"
        assert comparison["resolution_status"] == "RFI_PENDING"
        assert comparison["difference_type"] == "UNRESOLVED"


def test_analysis_replay_routes_return_analysis_artifacts():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        app = build_replay_test_app(run_dir)
        client = TestClient(app)

        runs_response = client.get("/api/replay/analysis-runs")
        assert runs_response.status_code == 200
        assert runs_response.json()["items"][0]["analysis_run_id"] == "AR-0001"

        results_response = client.get("/api/replay/analysis-runs/AR-0001/initial-results")
        assert results_response.status_code == 200
        assert len(results_response.json()["items"]) == 4

        queue_response = client.get("/api/replay/analysis-runs/AR-0001/review-queue")
        assert queue_response.status_code == 200
        queue_items = queue_response.json()["items"]
        assert len(queue_items) == 4
        assert any(item["item_type"] == "PROXY_REVIEW" for item in queue_items)


def test_analysis_replay_routes_return_404_for_missing_run():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        app = build_replay_test_app(run_dir)
        client = TestClient(app)

        response = client.get("/api/replay/analysis-runs/AR-NOPE/review-queue")

        assert response.status_code == 404
        assert "AR-NOPE" in response.json()["detail"]


def test_analysis_runtime_read_routes_ignore_legacy_artifact_source(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_ACCESS_MODE", "legacy")
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "artifact")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.get("/api/analysis-runs")

        assert response.status_code == 200
        assert [row["analysis_run_id"] for row in response.json()["items"]] == ["AR-0001", "AR-0002"]


def test_analysis_runtime_write_routes_ignore_legacy_artifact_source(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_ACCESS_MODE", "legacy")
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "artifact")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setenv("ANALYSIS_ARTIFACT_WRITE_MODE", "test")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events",
            json={
                "reviewer_id": "payload-user@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        assert response.status_code == 201
        assert response.json()["reviewer_id"] == "admin@local"
        assert session.query(AnalysisReviewEvent).filter_by(review_event_id="REV-0001").one()


def test_analysis_runtime_read_routes_ignore_runtime_artifact_source(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_ACCESS_MODE", "runtime")
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "artifact")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.get("/api/analysis-runs")

        assert response.status_code == 200
        assert [row["analysis_run_id"] for row in response.json()["items"]] == ["AR-0001", "AR-0002"]


def test_analysis_runtime_write_routes_ignore_runtime_artifact_source(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_ACCESS_MODE", "runtime")
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "artifact")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setenv("ANALYSIS_ARTIFACT_WRITE_MODE", "test")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events",
            json={
                "reviewer_id": "admin@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        assert response.status_code == 201
        assert response.json()["review_event_id"] == "REV-0001"


def test_analysis_replay_routes_return_artifacts_without_legacy_read_source(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        monkeypatch.setenv("ANALYSIS_ACCESS_MODE", "runtime")
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", fail_if_db_session_is_used)

        app = build_replay_test_app(run_dir)
        client = TestClient(app)

        runs_response = client.get("/api/replay/analysis-runs")
        assert runs_response.status_code == 200
        assert runs_response.json()["items"][0]["analysis_run_id"] == "AR-0001"

        results_response = client.get("/api/replay/analysis-runs/AR-0001/initial-results")
        assert results_response.status_code == 200
        assert len(results_response.json()["items"]) == 4

        queue_response = client.get("/api/replay/analysis-runs/AR-0001/review-queue")
        assert queue_response.status_code == 200
        assert len(queue_response.json()["items"]) == 4


def test_analysis_replay_write_route_requires_explicit_write_mode(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        monkeypatch.delenv("ANALYSIS_ARTIFACT_WRITE_MODE", raising=False)

        app = build_replay_test_app(run_dir)
        client = TestClient(app)

        response = client.post(
            "/api/replay/analysis-runs/AR-0001/review-queue/RQ-0004/review-events",
            json={
                "reviewer_id": "admin@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-05-29T10:17:00",
            },
        )

        assert response.status_code == 409
        assert "Artifact-backed analysis writes require explicit replay/test mode" in response.json()["detail"]


def test_analysis_replay_write_route_allows_explicit_test_write_mode(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        monkeypatch.setenv("ANALYSIS_ARTIFACT_WRITE_MODE", "test")

        app = build_replay_test_app(run_dir)
        client = TestClient(app)

        create_response = client.post(
            "/api/replay/analysis-runs/AR-0001/review-queue/RQ-0004/review-events",
            json={
                "reviewer_id": "payload-user@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-05-29T10:17:00",
            },
        )

        assert create_response.status_code == 201
        created = create_response.json()
        assert created["review_event_id"] == "REV-0001"
        assert created["reviewer_id"] == "payload-user@local"

        events_response = client.get(
            "/api/replay/analysis-runs/AR-0001/review-queue/RQ-0004/review-events"
        )
        assert events_response.status_code == 200
        assert events_response.json()["items"] == [created]


def test_analysis_source_defaults_to_runtime_db(monkeypatch):
    clear_analysis_authority_env(monkeypatch)

    session = make_session()
    monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
    service_iter = analysis_runs_route.get_analysis_read_service()
    try:
        service = next(service_iter)
        assert isinstance(service, AnalysisDbReadService)
    finally:
        service_iter.close()


def test_analysis_run_read_routes_can_select_db_projection(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_ACCESS_MODE", "runtime")
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        runs_response = client.get("/api/analysis-runs")
        assert runs_response.status_code == 200
        assert [row["analysis_run_id"] for row in runs_response.json()["items"]] == ["AR-0001", "AR-0002"]

        results_response = client.get("/api/analysis-runs/AR-0002/initial-results")
        assert results_response.status_code == 200
        proxy_result = next(row for row in results_response.json()["items"] if row["reason_code"] == "missing_amount")
        assert proxy_result["proxy_used"] == "true"
        assert proxy_result["raw_value"] == ""

        queue_response = client.get("/api/analysis-runs/AR-0002/review-queue")
        assert queue_response.status_code == 200
        assert len(queue_response.json()["items"]) == 3


def test_analysis_run_read_routes_default_to_db_projection(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        clear_analysis_authority_env(monkeypatch)
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.get("/api/analysis-runs")

        assert response.status_code == 200
        assert [row["analysis_run_id"] for row in response.json()["items"]] == ["AR-0001", "AR-0002"]


def test_analysis_run_write_routes_can_select_db_projection(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_ACCESS_MODE", "runtime")
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        create_response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events",
            json={
                "reviewer_id": "admin@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )
        assert create_response.status_code == 201
        created = create_response.json()
        assert created["review_event_id"] == "REV-0001"
        assert created["queue_item_id"] == "RQ-0005"

        list_response = client.get("/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events")
        assert list_response.status_code == 200
        assert list_response.json()["items"] == [created]

        queue_response = client.get("/api/analysis-runs/AR-0002/review-queue")
        queue_item = next(item for item in queue_response.json()["items"] if item["queue_item_id"] == "RQ-0005")
        assert queue_item["review_status"] == "ACCEPTED_EXCEPTION"
        assert queue_item["resolution_status"] == "RESOLVED"

        apply_response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/apply",
            json={
                "applied_value": "12300",
                "applied_unit": "kWh",
                "applied_policy": "ACCEPT_PROXY",
                "applied_by": "admin@local",
                "applied_at": "2026-06-01T10:16:00",
            },
        )
        assert apply_response.status_code == 201
        assert apply_response.json()["applied_id"] == "APP-0001"
        assert apply_response.json()["initial_result_id"] == "IAR-0006"

        comparison_response = client.get("/api/analysis-runs/AR-0002/review-queue/RQ-0005/comparison")
        assert comparison_response.status_code == 200
        comparison = comparison_response.json()
        assert comparison["initial_policy"] == "PROXY_USED"
        assert comparison["final_value"] == "12300"
        assert comparison["applied_policy"] == "ACCEPT_PROXY"
        assert comparison["difference_type"] == "NO_VALUE_CHANGE"


def test_analysis_run_write_routes_default_to_db_projection(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        clear_analysis_authority_env(monkeypatch)
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events",
            json={
                "reviewer_id": "payload-user@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        assert response.status_code == 201
        created = response.json()
        assert created["review_event_id"] == "REV-0001"
        assert created["reviewer_id"] == "admin@local"
        assert session.query(AnalysisReviewEvent).filter_by(review_event_id="REV-0001").one()


def test_analysis_run_db_review_event_route_uses_authenticated_reviewer_identity(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: fake_tier0_user("authenticated@local")
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events",
            json={
                "reviewer_id": "spoofed@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        assert response.status_code == 201
        assert response.json()["reviewer_id"] == "authenticated@local"
        assert session.query(AnalysisReviewEvent).one().reviewer_id == "authenticated@local"


def test_analysis_run_db_review_event_route_rejects_mismatched_action_transition(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events",
            json={
                "reviewer_id": "admin@local",
                "action": "REQUEST_EVIDENCE",
                "review_status": "NEEDS_EVIDENCE",
                "resolution_status": "RESOLVED",
                "review_reason": "supplier evidence required",
                "comment": "need meter backup",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        assert response.status_code == 409
        assert "REQUEST_EVIDENCE requires NEEDS_EVIDENCE/RFI_PENDING" in response.json()["detail"]
        assert session.query(AnalysisReviewEvent).count() == 0
        assert session.query(AnalysisAppliedResult).count() == 0


def test_analysis_run_db_apply_route_rejects_rfi_pending_review_item(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        event_response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events",
            json={
                "reviewer_id": "admin@local",
                "action": "REQUEST_EVIDENCE",
                "review_status": "NEEDS_EVIDENCE",
                "resolution_status": "RFI_PENDING",
                "review_reason": "supplier evidence required",
                "comment": "need meter backup",
                "created_at": "2026-06-01T10:15:00",
            },
        )
        assert event_response.status_code == 201

        apply_response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/apply",
            json={
                "applied_value": "12300",
                "applied_unit": "kWh",
                "applied_policy": "ACCEPT_PROXY",
                "applied_by": "admin@local",
                "applied_at": "2026-06-01T10:16:00",
            },
        )

        assert apply_response.status_code == 409
        assert "RESOLVED review state" in apply_response.json()["detail"]
        assert session.query(AnalysisAppliedResult).count() == 0


def test_analysis_run_db_resolve_route_records_review_and_apply_in_one_request(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/resolve",
            json={
                "reviewer_id": "admin@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
                "applied_result": {
                    "applied_value": "12300",
                    "applied_unit": "kWh",
                    "applied_policy": "ACCEPT_PROXY",
                    "applied_by": "admin@local",
                    "applied_at": "2026-06-01T10:16:00",
                },
            },
        )

        assert response.status_code == 201
        resolved = response.json()
        assert resolved["review_event"]["review_event_id"] == "REV-0001"
        assert resolved["applied_result"]["applied_id"] == "APP-0001"
        assert session.query(AnalysisReviewEvent).count() == 1
        assert session.query(AnalysisAppliedResult).count() == 1

        comparison_response = client.get("/api/analysis-runs/AR-0002/review-queue/RQ-0005/comparison")
        comparison = comparison_response.json()
        assert comparison["review_status"] == "ACCEPTED_EXCEPTION"
        assert comparison["final_value"] == "12300"
        assert comparison["difference_type"] == "NO_VALUE_CHANGE"


def test_analysis_run_db_resolve_route_uses_authenticated_reviewer_identity(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: fake_tier0_user("authenticated@local")
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/resolve",
            json={
                "reviewer_id": "spoofed@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        assert response.status_code == 201
        assert response.json()["review_event"]["reviewer_id"] == "authenticated@local"
        assert session.query(AnalysisReviewEvent).one().reviewer_id == "authenticated@local"


def test_analysis_run_db_apply_route_uses_authenticated_applied_by_identity(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: fake_tier0_user("authenticated@local")
        client = TestClient(app)

        client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/resolve",
            json={
                "reviewer_id": "spoofed@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/apply",
            json={
                "applied_value": "12300",
                "applied_unit": "kWh",
                "applied_policy": "ACCEPT_PROXY",
                "applied_by": "spoofed@local",
                "applied_at": "2026-06-01T10:16:00",
            },
        )

        assert response.status_code == 201
        assert response.json()["applied_by"] == "authenticated@local"
        assert session.query(AnalysisAppliedResult).one().applied_by == "authenticated@local"


def test_analysis_run_db_resolve_route_uses_authenticated_applied_by_identity(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: fake_tier0_user("authenticated@local")
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/resolve",
            json={
                "reviewer_id": "spoofed-reviewer@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
                "applied_result": {
                    "applied_value": "12300",
                    "applied_unit": "kWh",
                    "applied_policy": "ACCEPT_PROXY",
                    "applied_by": "spoofed-applier@local",
                    "applied_at": "2026-06-01T10:16:00",
                },
            },
        )

        assert response.status_code == 201
        assert response.json()["review_event"]["reviewer_id"] == "authenticated@local"
        assert response.json()["applied_result"]["applied_by"] == "authenticated@local"
        assert session.query(AnalysisAppliedResult).one().applied_by == "authenticated@local"


def test_analysis_run_db_resolve_route_rejects_mismatched_action_transition(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)
        monkeypatch.setattr(analysis_runs_route, "get_analysis_artifact_service", fail_if_artifact_service_is_used)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/resolve",
            json={
                "reviewer_id": "admin@local",
                "action": "REQUEST_EVIDENCE",
                "review_status": "NEEDS_EVIDENCE",
                "resolution_status": "RESOLVED",
                "review_reason": "supplier evidence required",
                "comment": "need meter backup",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        assert response.status_code == 409
        assert "REQUEST_EVIDENCE requires NEEDS_EVIDENCE/RFI_PENDING" in response.json()["detail"]
        assert session.query(AnalysisReviewEvent).count() == 0
        assert session.query(AnalysisAppliedResult).count() == 0


def test_replay_review_event_routes_append_and_list_events(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        monkeypatch.setenv("ANALYSIS_ARTIFACT_WRITE_MODE", "test")
        app = build_replay_test_app(run_dir)
        client = TestClient(app)

        create_response = client.post(
            "/api/replay/analysis-runs/AR-0001/review-queue/RQ-0004/review-events",
            json={
                "reviewer_id": "admin@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-05-29T10:17:00",
            },
        )
        assert create_response.status_code == 201
        created = create_response.json()
        assert created["review_event_id"] == "REV-0001"
        assert created["queue_item_id"] == "RQ-0004"
        assert created["action"] == "ACCEPT_PROXY"

        list_response = client.get("/api/replay/analysis-runs/AR-0001/review-queue/RQ-0004/review-events")
        assert list_response.status_code == 200
        assert list_response.json()["items"] == [created]

        queue_response = client.get("/api/replay/analysis-runs/AR-0001/review-queue")
        proxy_item = next(item for item in queue_response.json()["items"] if item["queue_item_id"] == "RQ-0004")
        assert proxy_item["auto_status"] == "AUTO_WATCH"
        assert proxy_item["review_status"] == "ACCEPTED_EXCEPTION"
        assert proxy_item["resolution_status"] == "RESOLVED"


def test_replay_review_event_routes_return_404_for_missing_queue_item(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        monkeypatch.setenv("ANALYSIS_ARTIFACT_WRITE_MODE", "test")
        app = build_replay_test_app(run_dir)
        client = TestClient(app)

        response = client.post(
            "/api/replay/analysis-runs/AR-0001/review-queue/RQ-NOPE/review-events",
            json={
                "reviewer_id": "admin@local",
                "action": "CONFIRM",
                "review_status": "HUMAN_CONFIRMED",
                "resolution_status": "OPEN",
                "review_reason": "unexplained_intensity_spike",
                "comment": "missing queue item",
                "created_at": "2026-05-29T10:17:00",
            },
        )

        assert response.status_code == 404
        assert "RQ-NOPE" in response.json()["detail"]


def test_replay_apply_and_comparison_routes_return_final_result_view(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        monkeypatch.setenv("ANALYSIS_ARTIFACT_WRITE_MODE", "test")
        app = build_replay_test_app(run_dir)
        client = TestClient(app)

        client.post(
            "/api/replay/analysis-runs/AR-0001/review-queue/RQ-0004/review-events",
            json={
                "reviewer_id": "admin@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-05-29T10:17:00",
            },
        )

        apply_response = client.post(
            "/api/replay/analysis-runs/AR-0001/review-queue/RQ-0004/apply",
            json={
                "applied_value": "12400",
                "applied_unit": "kWh",
                "applied_policy": "ACCEPT_PROXY",
                "applied_by": "admin@local",
                "applied_at": "2026-05-29T10:18:00",
            },
        )
        assert apply_response.status_code == 201
        assert apply_response.json()["applied_id"] == "APP-0001"
        assert apply_response.json()["analysis_run_id"] == "AR-0001"

        comparison_response = client.get("/api/replay/analysis-runs/AR-0001/review-queue/RQ-0004/comparison")

        assert comparison_response.status_code == 200
        comparison = comparison_response.json()
        assert comparison["initial_policy"] == "PROXY_USED"
        assert comparison["final_value"] == "12400"
        assert comparison["applied_policy"] == "ACCEPT_PROXY"
        assert comparison["review_status"] == "ACCEPTED_EXCEPTION"
        assert comparison["difference_type"] == "NO_VALUE_CHANGE"


def build_replay_test_app(run_dir: Path) -> FastAPI:
    app = FastAPI()
    app.include_router(replay_router)
    service = AnalysisArtifactService(run_dir)
    app.dependency_overrides[get_analysis_artifact_service] = lambda: service
    app.dependency_overrides[get_current_user] = fake_tier0_user
    return app


def fake_tier0_user(email: str = "admin@local"):
    class Company:
        tier_level = 0

    class User:
        company = Company()

    user = User()
    user.email = email
    return user


def fail_if_artifact_service_is_used():
    raise AssertionError("expected analysis route to use selected DB service")


def fail_if_db_session_is_used():
    raise AssertionError("expected replay route to use selected artifact service")


def generate_analysis_run(base_dir: Path) -> Path:
    run_dir = base_dir / "anomaly_mvp_v1_seed_1"
    generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")
    return run_dir


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def generate_analyzed_run(tmpdir: Path) -> Path:
    from tools.synthetic_data.injection_analysis import analyze_injection_batch
    from tools.synthetic_data.injection_batches import generate_injection_batch

    run_dir = generate_analysis_run(tmpdir)
    batch = generate_injection_batch(
        run_dir=run_dir,
        scenario_name="monthly_variation",
        period="2026-06",
        seed=42,
    )
    analyze_injection_batch(run_dir=run_dir, batch_id=batch.batch_id)
    return run_dir
