from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from services.analysis_artifact_importer import import_analysis_artifact_bundle
from services.analysis_db_service import AnalysisDbReadService
from tools.synthetic_data.schema import ANALYSIS_HEADERS


def test_analysis_db_read_service_lists_imported_projection_with_csv_compatible_shape():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        run_dir = generate_analyzed_run(Path(tmpdir))
        import_analysis_artifact_bundle(session, run_dir)

        service = AnalysisDbReadService(session, bundle_id="anomaly_mvp_v1_seed_1")

        runs = service.list_runs()
        assert [row["analysis_run_id"] for row in runs] == ["AR-0001", "AR-0002"]
        assert list(runs[0]) == ANALYSIS_HEADERS["analysis_runs.csv"]
        assert service.get_run("AR-0002")["input_source"] == "injection_batch"

        initial_results = service.list_initial_results("AR-0002")
        assert len(initial_results) == 4
        assert list(initial_results[0]) == ANALYSIS_HEADERS["initial_analysis_results.csv"]
        proxy_result = next(row for row in initial_results if row["reason_code"] == "missing_amount")
        assert proxy_result["raw_value"] == ""
        assert proxy_result["proxy_used"] == "true"
        assert proxy_result["proxy_value"] == "12300"
        assert proxy_result["score"] == "0.62"

        queue_items = service.list_review_queue_items("AR-0002")
        assert len(queue_items) == 3
        assert list(queue_items[0]) == ANALYSIS_HEADERS["review_queue_items.csv"]
        queue_item = service.get_review_queue_item("AR-0002", "RQ-0005")
        assert queue_item["initial_result_id"] == proxy_result["initial_result_id"]
        assert queue_item["assigned_to"] == ""
        assert queue_item["review_status"] == "UNREVIEWED"


def test_analysis_db_read_service_raises_key_error_for_missing_run():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        service = AnalysisDbReadService(session, bundle_id="anomaly_mvp_v1_seed_1")

        with pytest.raises(KeyError, match="AR-NOPE"):
            service.list_review_queue_items("AR-NOPE")


def test_analysis_db_read_service_scopes_duplicate_run_ids_by_bundle():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir), run_name="bundle_a", seed=1))
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir), run_name="bundle_b", seed=2))

        first_bundle = AnalysisDbReadService(session, bundle_id="bundle_a")
        second_bundle = AnalysisDbReadService(session, bundle_id="bundle_b")

        assert first_bundle.get_run("AR-0001")["artifact_run_id"] == "bundle_a"
        assert second_bundle.get_run("AR-0001")["artifact_run_id"] == "bundle_b"
        assert {row["artifact_run_id"] for row in second_bundle.list_runs()} == {"bundle_b"}


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def generate_analyzed_run(tmpdir: Path, *, run_name: str = "anomaly_mvp_v1_seed_1", seed: int = 1) -> Path:
    from tools.synthetic_data.generator import generate_db_seed_run
    from tools.synthetic_data.injection_analysis import analyze_injection_batch
    from tools.synthetic_data.injection_batches import generate_injection_batch

    run_dir = tmpdir / run_name
    generate_db_seed_run(out_dir=run_dir, seed=seed, profile_name="anomaly_mvp_v1")
    batch = generate_injection_batch(
        run_dir=run_dir,
        scenario_name="monthly_variation",
        period="2026-06",
        seed=42,
    )
    analyze_injection_batch(run_dir=run_dir, batch_id=batch.batch_id)
    return run_dir
