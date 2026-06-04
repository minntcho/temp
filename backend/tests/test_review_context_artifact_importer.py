from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from database.models import SubmissionAnalysisQueueLink
from services.analysis_artifact_importer import import_analysis_artifact_bundle
from services.review_context_artifact_importer import import_review_context_artifact_bundle
from services.review_runtime_context_service import ReviewRuntimeContextService
from services.synthetic_artifact_importer import import_synthetic_artifact_bundle
from tools.synthetic_data.jsonl_io import read_jsonl, write_jsonl


def test_import_review_context_artifact_bundle_persists_direct_links_and_is_idempotent():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analyzed_run(Path(tmpdir))
        session = make_session()
        import_prerequisites(session, run_dir)

        result = import_review_context_artifact_bundle(session, run_dir)
        second = import_review_context_artifact_bundle(session, run_dir)

        assert result.bundle_id == "anomaly_mvp_v1_seed_1"
        assert result.record_counts == {"submission_analysis_queue_links": 2}
        assert result.validated_artifact_count >= 11
        assert second.record_counts == result.record_counts
        assert session.query(SubmissionAnalysisQueueLink).count() == 2

        power_links = ReviewRuntimeContextService.list_links_for_submission(session, 9201)
        lng_links = ReviewRuntimeContextService.list_links_for_submission(session, 9202)

        assert len(power_links) == 1
        assert power_links[0].source == "synthetic_generator"
        assert power_links[0].queue_item_id == "RQ-0001"
        assert power_links[0].initial_result_id == "IAR-0001"
        assert power_links[0].activity_id == 9201
        assert power_links[0].field_path == "activity_data.total_power"

        assert len(lng_links) == 1
        assert lng_links[0].source == "synthetic_generator"
        assert lng_links[0].queue_item_id == "RQ-0003"
        assert lng_links[0].initial_result_id == "IAR-0003"
        assert lng_links[0].activity_id == 9202
        assert lng_links[0].field_path == "activity_data.total_lng"


def test_import_review_context_artifact_bundle_rejects_bundle_mismatch_before_commit():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analyzed_run(Path(tmpdir))
        rows = review_context_rows(run_dir)
        rows[0]["synthetic_bundle_id"] = "wrong_bundle"
        replace_review_context_rows(run_dir, rows)
        session = make_session()
        import_prerequisites(session, run_dir)

        with pytest.raises(ValueError, match="synthetic_bundle_id mismatch"):
            import_review_context_artifact_bundle(session, run_dir)

        assert session.query(SubmissionAnalysisQueueLink).count() == 0


def test_import_review_context_artifact_bundle_rejects_missing_queue_item_atomically():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analyzed_run(Path(tmpdir))
        rows = review_context_rows(run_dir)
        rows[1]["queue_item_id"] = "RQ-MISSING"
        replace_review_context_rows(run_dir, rows)
        session = make_session()
        import_prerequisites(session, run_dir)

        with pytest.raises(ValueError, match="queue_item_id not found"):
            import_review_context_artifact_bundle(session, run_dir)

        assert session.query(SubmissionAnalysisQueueLink).count() == 0


def test_import_review_context_artifact_bundle_rejects_activity_from_another_submission():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analyzed_run(Path(tmpdir))
        rows = review_context_rows(run_dir)
        rows[0]["act_id"] = rows[1]["act_id"]
        replace_review_context_rows(run_dir, rows)
        session = make_session()
        import_prerequisites(session, run_dir)

        with pytest.raises(ValueError, match="act_id 9202 belongs to sub_id 9202"):
            import_review_context_artifact_bundle(session, run_dir)

        assert session.query(SubmissionAnalysisQueueLink).count() == 0


def test_import_review_context_artifact_bundle_rejects_unknown_activity_field_path():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analyzed_run(Path(tmpdir))
        rows = review_context_rows(run_dir)
        rows[0]["field_path"] = "activity_data.total_pwoer"
        replace_review_context_rows(run_dir, rows)
        session = make_session()
        import_prerequisites(session, run_dir)

        with pytest.raises(ValueError, match="unsupported activity_data field"):
            import_review_context_artifact_bundle(session, run_dir)

        assert session.query(SubmissionAnalysisQueueLink).count() == 0


def test_import_review_context_artifact_bundle_rejects_null_activity_field_value():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_analyzed_run(Path(tmpdir))
        rows = review_context_rows(run_dir)
        rows[0]["field_path"] = "activity_data.total_lng"
        replace_review_context_rows(run_dir, rows)
        session = make_session()
        import_prerequisites(session, run_dir)

        with pytest.raises(ValueError, match="points at a null activity value"):
            import_review_context_artifact_bundle(session, run_dir)

        assert session.query(SubmissionAnalysisQueueLink).count() == 0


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


def import_prerequisites(session, run_dir: Path) -> None:
    import_synthetic_artifact_bundle(session, run_dir)
    import_analysis_artifact_bundle(session, run_dir)


def review_context_rows(run_dir: Path) -> list[dict[str, Any]]:
    return read_jsonl(run_dir / "artifacts" / "review_context" / "submission_analysis_queue_links.jsonl")


def replace_review_context_rows(run_dir: Path, rows: list[dict[str, Any]]) -> None:
    artifact_path = run_dir / "artifacts" / "review_context" / "submission_analysis_queue_links.jsonl"
    stats = write_jsonl(artifact_path, rows)
    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for artifact in manifest["artifacts"]:
        if artifact.get("artifact_id") == "submission_analysis_queue_links":
            artifact["sha256"] = stats.sha256
            artifact["row_count"] = stats.row_count
            break
    else:
        raise AssertionError("missing review context artifact")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
