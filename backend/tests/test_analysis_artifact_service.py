from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from routes.auth import get_current_user
from routes.analysis_runs import get_analysis_artifact_service, router
from services.analysis_artifact_service import AnalysisArtifactService
from tools.synthetic_data.generator import generate_db_seed_run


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


def test_analysis_run_routes_return_analysis_artifacts():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        app = build_test_app(run_dir)
        client = TestClient(app)

        runs_response = client.get("/api/analysis-runs")
        assert runs_response.status_code == 200
        assert runs_response.json()["items"][0]["analysis_run_id"] == "AR-0001"

        results_response = client.get("/api/analysis-runs/AR-0001/initial-results")
        assert results_response.status_code == 200
        assert len(results_response.json()["items"]) == 4

        queue_response = client.get("/api/analysis-runs/AR-0001/review-queue")
        assert queue_response.status_code == 200
        queue_items = queue_response.json()["items"]
        assert len(queue_items) == 4
        assert any(item["item_type"] == "PROXY_REVIEW" for item in queue_items)


def test_analysis_run_routes_return_404_for_missing_run():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analysis_run(Path(tmpdir))
        app = build_test_app(run_dir)
        client = TestClient(app)

        response = client.get("/api/analysis-runs/AR-NOPE/review-queue")

        assert response.status_code == 404
        assert "AR-NOPE" in response.json()["detail"]


def build_test_app(run_dir: Path) -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_analysis_artifact_service] = lambda: AnalysisArtifactService(run_dir)
    app.dependency_overrides[get_current_user] = fake_tier0_user
    return app


def fake_tier0_user():
    class Company:
        tier_level = 0

    class User:
        company = Company()

    return User()


def generate_analysis_run(base_dir: Path) -> Path:
    run_dir = base_dir / "anomaly_mvp_v1_seed_1"
    generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")
    return run_dir
