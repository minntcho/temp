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
from database.models import (
    AnalysisAppliedResult,
    AnalysisReviewEvent,
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
)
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


def test_import_analysis_artifact_bundle_loads_review_events_and_applied_results():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analyzed_run(Path(tmpdir))
        add_review_and_applied_artifacts(run_dir)
        session = make_session()

        result = import_analysis_artifact_bundle(session, run_dir)

        assert result.record_counts["review_events"] == 1
        assert result.record_counts["applied_results"] == 1

        event = session.query(AnalysisReviewEvent).filter_by(review_event_id="REV-0001").one()
        assert event.synthetic_bundle_id == "anomaly_mvp_v1_seed_1"
        assert event.analysis_run_id == "AR-0002"
        assert event.queue_item_id == "RQ-0004"
        assert event.action == "ACCEPT_PROXY"
        assert event.review_status == "ACCEPTED_EXCEPTION"
        assert event.resolution_status == "RESOLVED"

        applied = session.query(AnalysisAppliedResult).filter_by(applied_id="APP-0001").one()
        assert applied.synthetic_bundle_id == "anomaly_mvp_v1_seed_1"
        assert applied.review_event_id == "REV-0001"
        assert applied.analysis_run_id == "AR-0002"
        assert applied.queue_item_id == "RQ-0004"
        assert applied.initial_result_id == "IAR-0004"
        assert applied.applied_value == "12400"
        assert applied.applied_policy == "ACCEPT_PROXY"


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


def add_review_and_applied_artifacts(run_dir: Path) -> None:
    import json

    from tools.synthetic_data.artifact_manifest import ArtifactEntry, write_manifest
    from tools.synthetic_data.jsonl_io import write_jsonl

    review_events_path = run_dir / "analysis" / "review_events.jsonl"
    applied_results_path = run_dir / "analysis" / "applied_results.jsonl"
    write_jsonl(
        review_events_path,
        [
            {
                "review_event_id": "REV-0001",
                "analysis_run_id": "AR-0002",
                "queue_item_id": "RQ-0004",
                "reviewer_id": "admin@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-05-29T10:17:00",
            }
        ],
    )
    write_jsonl(
        applied_results_path,
        [
            {
                "applied_id": "APP-0001",
                "review_event_id": "REV-0001",
                "analysis_run_id": "AR-0002",
                "queue_item_id": "RQ-0004",
                "initial_result_id": "IAR-0004",
                "applied_value": "12400",
                "applied_unit": "kWh",
                "applied_policy": "ACCEPT_PROXY",
                "applied_by": "admin@local",
                "applied_at": "2026-05-29T10:18:00",
            }
        ],
    )

    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["artifacts"].extend(
        [
            ArtifactEntry.from_file(
                artifact_id="review_events",
                schema_version="1.0",
                bundle_root=run_dir,
                path=review_events_path,
                role="analysis",
                import_target="analysis_review_events",
                depends_on=("analysis_runs", "review_queue_items"),
            ).to_dict(),
            ArtifactEntry.from_file(
                artifact_id="applied_results",
                schema_version="1.0",
                bundle_root=run_dir,
                path=applied_results_path,
                role="analysis",
                import_target="analysis_applied_results",
                depends_on=("analysis_runs", "review_queue_items", "initial_analysis_results"),
            ).to_dict(),
        ]
    )
    write_manifest(manifest_path, manifest)
