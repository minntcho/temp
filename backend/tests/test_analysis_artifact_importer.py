from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from database.models import AnalysisReviewQueueItem, AnalysisRun, InitialAnalysisResult
from services.analysis_artifact_importer import import_analysis_artifact_bundle


def test_import_analysis_artifact_bundle_loads_analysis_jsonl_projection():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analyzed_run(Path(tmpdir))
        session = make_session()

        result = import_analysis_artifact_bundle(session, run_dir)

        assert result.bundle_id == "anomaly_mvp_v1_seed_1"
        assert result.record_counts == {
            "analysis_runs": 2,
            "initial_analysis_results": 8,
            "review_queue_items": 7,
        }
        assert result.validated_artifact_count >= 10

        assert session.query(AnalysisRun).count() == 2
        assert session.query(InitialAnalysisResult).count() == 8
        assert session.query(AnalysisReviewQueueItem).count() == 7

        run = session.query(AnalysisRun).filter_by(analysis_run_id="AR-0002").one()
        assert run.synthetic_bundle_id == "anomaly_mvp_v1_seed_1"
        assert run.input_source == "injection_batch"
        assert run.status == "COMPLETED"

        proxy_result = (
            session.query(InitialAnalysisResult)
            .filter_by(analysis_run_id="AR-0002", reason_code="missing_amount")
            .one()
        )
        assert proxy_result.synthetic_bundle_id == "anomaly_mvp_v1_seed_1"
        assert proxy_result.raw_value is None
        assert proxy_result.proxy_used is True
        assert proxy_result.proxy_reason == "company_baseline_proxy"

        queue_item = (
            session.query(AnalysisReviewQueueItem)
            .filter_by(analysis_run_id="AR-0002", initial_result_id=proxy_result.initial_result_id)
            .one()
        )
        assert queue_item.synthetic_bundle_id == "anomaly_mvp_v1_seed_1"
        assert queue_item.item_type == "PROXY_REVIEW"
        assert queue_item.review_status == "UNREVIEWED"


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def generate_analyzed_run(tmpdir: Path) -> Path:
    from tools.synthetic_data.generator import generate_db_seed_run
    from tools.synthetic_data.injection_analysis import analyze_injection_batch
    from tools.synthetic_data.injection_batches import generate_injection_batch

    run_dir = tmpdir / "anomaly_mvp_v1_seed_1"
    generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")
    batch = generate_injection_batch(
        run_dir=run_dir,
        scenario_name="monthly_variation",
        period="2026-06",
        seed=42,
    )
    analyze_injection_batch(run_dir=run_dir, batch_id=batch.batch_id)
    return run_dir
