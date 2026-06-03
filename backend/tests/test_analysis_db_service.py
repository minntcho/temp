from __future__ import annotations

import json
import re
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
from database.models import AnalysisAppliedResult, AnalysisReviewEvent, InitialAnalysisResult
import services.runtime_id_generation as runtime_id_generation
from services.analysis_artifact_importer import import_analysis_artifact_bundle
from services.analysis_db_service import AnalysisDbReadService
from services.analysis_review_command_service import (
    AnalysisReviewCommandService,
    AppliedResultCommand,
    InvalidAnalysisReviewTransition,
    ResolveReviewItemCommand,
    ReviewEventCommand,
)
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


def test_analysis_review_command_service_appends_review_events_and_projects_queue_status():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        read_service = AnalysisDbReadService(session, bundle_id="anomaly_mvp_v1_seed_1")
        command_service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        assert read_service.list_review_events("AR-0002", "RQ-0005") == []

        event = command_service.append_review_event(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            event=ReviewEventCommand(
                reviewer_id="admin@local",
                action="ACCEPT_PROXY",
                review_status="ACCEPTED_EXCEPTION",
                resolution_status="RESOLVED",
                review_reason="proxy_reasonable",
                comment="",
                created_at="2026-06-01T10:15:00",
            ),
        )

        assert_runtime_id(event["review_event_id"], "REV")
        assert event == {
            "review_event_id": event["review_event_id"],
            "analysis_run_id": "AR-0002",
            "queue_item_id": "RQ-0005",
            "reviewer_id": "admin@local",
            "action": "ACCEPT_PROXY",
            "review_status": "ACCEPTED_EXCEPTION",
            "resolution_status": "RESOLVED",
            "review_reason": "proxy_reasonable",
            "comment": "",
            "created_at": "2026-06-01T10:15:00",
        }
        assert read_service.list_review_events("AR-0002", "RQ-0005") == [event]

        queue_item = read_service.get_review_queue_item("AR-0002", "RQ-0005")
        assert queue_item["review_status"] == "ACCEPTED_EXCEPTION"
        assert queue_item["resolution_status"] == "RESOLVED"


def test_analysis_review_command_service_rejects_mismatched_review_event_action_transition():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        command_service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        with pytest.raises(
            InvalidAnalysisReviewTransition,
            match="REQUEST_EVIDENCE requires NEEDS_EVIDENCE/RFI_PENDING",
        ):
            command_service.append_review_event(
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                event=ReviewEventCommand(
                    reviewer_id="admin@local",
                    action="REQUEST_EVIDENCE",
                    review_status="NEEDS_EVIDENCE",
                    resolution_status="RESOLVED",
                    review_reason="supplier evidence required",
                    comment="need meter backup",
                    created_at="2026-06-01T10:15:00",
                ),
            )

        assert session.query(AnalysisReviewEvent).count() == 0
        assert session.query(AnalysisAppliedResult).count() == 0


def test_analysis_review_command_service_can_validate_with_custom_rule_catalog():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        run_dir = generate_analyzed_run(Path(tmpdir))
        import_analysis_artifact_bundle(session, run_dir)
        rules_path = Path(tmpdir) / "analysis_review_transitions.json"
        rules_path.write_text(
            json.dumps(
                {
                    "schema_version": "analysis_review_transitions.v1",
                    "rules": [
                        {
                            "action": "ESCALATE_TO_MANAGER",
                            "review_status": "NEEDS_MANAGER_REVIEW",
                            "resolution_status": "ESCALATED",
                            "allows_applied_result": False,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        command_service = AnalysisReviewCommandService(
            session,
            bundle_id="anomaly_mvp_v1_seed_1",
            transition_rules_path=rules_path,
        )

        with pytest.raises(
            InvalidAnalysisReviewTransition,
            match="ESCALATE_TO_MANAGER requires NEEDS_MANAGER_REVIEW/ESCALATED",
        ):
            command_service.append_review_event(
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                event=ReviewEventCommand(
                    reviewer_id="admin@local",
                    action="ESCALATE_TO_MANAGER",
                    review_status="NEEDS_MANAGER_REVIEW",
                    resolution_status="RESOLVED",
                    review_reason="manager review required",
                    comment="custom rule catalog applies",
                    created_at="2026-06-01T10:15:00",
                ),
            )

        assert session.query(AnalysisReviewEvent).count() == 0


def test_analysis_review_command_service_appends_applied_result_and_builds_comparison():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        read_service = AnalysisDbReadService(session, bundle_id="anomaly_mvp_v1_seed_1")
        command_service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        event = command_service.append_review_event(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            event=ReviewEventCommand(
                reviewer_id="admin@local",
                action="ACCEPT_PROXY",
                review_status="ACCEPTED_EXCEPTION",
                resolution_status="RESOLVED",
                review_reason="proxy_reasonable",
                created_at="2026-06-01T10:15:00",
            ),
        )

        applied = command_service.append_applied_result(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            result=AppliedResultCommand(
                applied_value="12300",
                applied_unit="kWh",
                applied_policy="ACCEPT_PROXY",
                applied_by="admin@local",
                applied_at="2026-06-01T10:16:00",
            ),
        )

        assert_runtime_id(applied["applied_id"], "APP")
        assert applied == {
            "applied_id": applied["applied_id"],
            "review_event_id": event["review_event_id"],
            "analysis_run_id": "AR-0002",
            "queue_item_id": "RQ-0005",
            "initial_result_id": "IAR-0006",
            "applied_value": "12300",
            "applied_unit": "kWh",
            "applied_policy": "ACCEPT_PROXY",
            "applied_by": "admin@local",
            "applied_at": "2026-06-01T10:16:00",
        }

        comparison = read_service.get_review_queue_comparison("AR-0002", "RQ-0005")
        assert comparison["raw_value"] == ""
        assert comparison["initial_value"] == "12300"
        assert comparison["initial_policy"] == "PROXY_USED"
        assert comparison["final_value"] == "12300"
        assert comparison["applied_policy"] == "ACCEPT_PROXY"
        assert comparison["review_status"] == "ACCEPTED_EXCEPTION"
        assert comparison["resolution_status"] == "RESOLVED"
        assert comparison["difference_type"] == "NO_VALUE_CHANGE"


def test_analysis_review_command_service_does_not_reuse_existing_runtime_record_ids():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        session.add(
            AnalysisReviewEvent(
                synthetic_bundle_id="anomaly_mvp_v1_seed_1",
                review_event_id="REV-0003",
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                reviewer_id="admin@local",
                action="REQUEST_EVIDENCE",
                review_status="NEEDS_EVIDENCE",
                resolution_status="RFI_PENDING",
                review_reason="unit_conflict",
                comment="existing imported event",
                created_at="2026-06-01T10:10:00",
            )
        )
        session.add(
            AnalysisAppliedResult(
                synthetic_bundle_id="anomaly_mvp_v1_seed_1",
                applied_id="APP-0003",
                review_event_id="REV-0003",
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                initial_result_id="IAR-0006",
                applied_value="12200",
                applied_unit="kWh",
                applied_policy="CORRECT_VALUE",
                applied_by="admin@local",
                applied_at="2026-06-01T10:11:00",
            )
        )
        session.commit()
        service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        event = service.append_review_event(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            event=ReviewEventCommand(
                reviewer_id="admin@local",
                action="ACCEPT_PROXY",
                review_status="ACCEPTED_EXCEPTION",
                resolution_status="RESOLVED",
                review_reason="proxy_reasonable",
                created_at="2026-06-01T10:15:00",
            ),
        )
        applied = service.append_applied_result(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            result=AppliedResultCommand(
                applied_value="12300",
                applied_unit="kWh",
                applied_policy="ACCEPT_PROXY",
                applied_by="admin@local",
                applied_at="2026-06-01T10:16:00",
            ),
        )

        assert_runtime_id(event["review_event_id"], "REV")
        assert_runtime_id(applied["applied_id"], "APP")
        assert event["review_event_id"] != "REV-0003"
        assert applied["applied_id"] != "APP-0003"
        assert applied["review_event_id"] == event["review_event_id"]


def test_analysis_review_command_service_rejects_apply_before_review_resolution():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        with pytest.raises(InvalidAnalysisReviewTransition, match="requires a RESOLVED review state"):
            service.append_applied_result(
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                result=AppliedResultCommand(
                    applied_value="12300",
                    applied_unit="kWh",
                    applied_policy="ACCEPT_PROXY",
                    applied_by="admin@local",
                    applied_at="2026-06-01T10:16:00",
                ),
            )

        assert session.query(AnalysisAppliedResult).count() == 0


def test_analysis_review_command_service_rejects_apply_while_review_waits_for_evidence():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        service.append_review_event(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            event=ReviewEventCommand(
                reviewer_id="admin@local",
                action="REQUEST_EVIDENCE",
                review_status="NEEDS_EVIDENCE",
                resolution_status="RFI_PENDING",
                review_reason="supplier evidence required",
                comment="need meter backup",
                created_at="2026-06-01T10:15:00",
            ),
        )

        with pytest.raises(InvalidAnalysisReviewTransition, match="requires a RESOLVED review state"):
            service.append_applied_result(
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                result=AppliedResultCommand(
                    applied_value="12300",
                    applied_unit="kWh",
                    applied_policy="ACCEPT_PROXY",
                    applied_by="admin@local",
                    applied_at="2026-06-01T10:16:00",
                ),
            )

        assert session.query(AnalysisAppliedResult).count() == 0


def test_analysis_review_command_service_applies_after_resolved_review_event():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        command_service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        event = command_service.append_review_event(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            event=ReviewEventCommand(
                reviewer_id="admin@local",
                action="ACCEPT_PROXY",
                review_status="ACCEPTED_EXCEPTION",
                resolution_status="RESOLVED",
                review_reason="proxy_reasonable",
                comment="accepted baseline proxy",
                created_at="2026-06-01T10:15:00",
            ),
        )
        applied = command_service.append_applied_result(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            result=AppliedResultCommand(
                applied_value="12300",
                applied_unit="kWh",
                applied_policy="ACCEPT_PROXY",
                applied_by="admin@local",
                applied_at="2026-06-01T10:16:00",
            ),
        )

        assert_runtime_id(event["review_event_id"], "REV")
        assert_runtime_id(applied["applied_id"], "APP")
        assert applied["review_event_id"] == event["review_event_id"]
        read_service = AnalysisDbReadService(session, bundle_id="anomaly_mvp_v1_seed_1")
        comparison = read_service.get_review_queue_comparison("AR-0002", "RQ-0005")
        assert comparison["review_status"] == "ACCEPTED_EXCEPTION"
        assert comparison["resolution_status"] == "RESOLVED"
        assert comparison["final_value"] == "12300"
        assert comparison["applied_policy"] == "ACCEPT_PROXY"


def test_review_decision_does_not_mutate_initial_analysis_result():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        command_service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")
        initial_result = (
            session.query(InitialAnalysisResult)
            .filter_by(
                synthetic_bundle_id="anomaly_mvp_v1_seed_1",
                analysis_run_id="AR-0002",
                initial_result_id="IAR-0006",
            )
            .one()
        )
        initial_snapshot = (
            initial_result.raw_value,
            initial_result.normalized_value,
            initial_result.auto_status,
            initial_result.score,
            initial_result.severity,
            initial_result.reason_code,
            initial_result.proxy_used,
            initial_result.proxy_value,
            initial_result.proxy_reason,
        )

        result = command_service.resolve_review_item(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            command=ResolveReviewItemCommand(
                reviewer_id="admin@local",
                action="CORRECT_VALUE",
                review_status="CORRECTED",
                resolution_status="RESOLVED",
                review_reason="manual_correction",
                comment="corrected reviewed value",
                created_at="2026-06-01T10:15:00",
                applied_result=AppliedResultCommand(
                    applied_value="99999",
                    applied_unit="kWh",
                    applied_policy="CORRECT_VALUE",
                    applied_by="admin@local",
                    applied_at="2026-06-01T10:16:00",
                ),
            ),
        )
        session.refresh(initial_result)

        assert result["applied_result"]["initial_result_id"] == "IAR-0006"
        assert result["applied_result"]["applied_value"] == "99999"
        assert (
            initial_result.raw_value,
            initial_result.normalized_value,
            initial_result.auto_status,
            initial_result.score,
            initial_result.severity,
            initial_result.reason_code,
            initial_result.proxy_used,
            initial_result.proxy_value,
            initial_result.proxy_reason,
        ) == initial_snapshot


def test_analysis_review_command_service_resolves_review_item_with_single_command():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        command_service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        result = command_service.resolve_review_item(
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            command=ResolveReviewItemCommand(
                reviewer_id="admin@local",
                action="ACCEPT_PROXY",
                review_status="ACCEPTED_EXCEPTION",
                resolution_status="RESOLVED",
                review_reason="proxy_reasonable",
                comment="accepted baseline proxy",
                created_at="2026-06-01T10:15:00",
                applied_result=AppliedResultCommand(
                    applied_value="12300",
                    applied_unit="kWh",
                    applied_policy="ACCEPT_PROXY",
                    applied_by="admin@local",
                    applied_at="2026-06-01T10:16:00",
                ),
            ),
        )

        assert_runtime_id(result["review_event"]["review_event_id"], "REV")
        assert_runtime_id(result["applied_result"]["applied_id"], "APP")
        assert result["applied_result"]["review_event_id"] == result["review_event"]["review_event_id"]
        assert result["applied_result"]["initial_result_id"] == "IAR-0006"

        read_service = AnalysisDbReadService(session, bundle_id="anomaly_mvp_v1_seed_1")
        comparison = read_service.get_review_queue_comparison("AR-0002", "RQ-0005")
        assert comparison["review_status"] == "ACCEPTED_EXCEPTION"
        assert comparison["resolution_status"] == "RESOLVED"
        assert comparison["final_value"] == "12300"
        assert comparison["difference_type"] == "NO_VALUE_CHANGE"


@pytest.mark.parametrize("autocommit", [True, False])
def test_resolve_review_item_rolls_back_if_applied_runtime_id_generation_fails(monkeypatch, autocommit):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        session.add(
            AnalysisAppliedResult(
                synthetic_bundle_id="anomaly_mvp_v1_seed_1",
                applied_id="APP-cccccccccccccccc",
                review_event_id="REV-existing",
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                initial_result_id="IAR-0006",
                applied_value="12200",
                applied_unit="kWh",
                applied_policy="CORRECT_VALUE",
                applied_by="admin@local",
                applied_at="2026-06-01T10:11:00",
            )
        )
        session.commit()
        tokens = iter(["aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", *(["cccccccccccccccccccccccccccccccc"] * 20)])
        monkeypatch.setattr(runtime_id_generation, "_uuid_hex", lambda: next(tokens))
        command_service = AnalysisReviewCommandService(
            session,
            bundle_id="anomaly_mvp_v1_seed_1",
            autocommit=autocommit,
        )

        with pytest.raises(RuntimeError, match="could not generate unique runtime id for prefix APP"):
            command_service.resolve_review_item(
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                command=ResolveReviewItemCommand(
                    reviewer_id="admin@local",
                    action="ACCEPT_PROXY",
                    review_status="ACCEPTED_EXCEPTION",
                    resolution_status="RESOLVED",
                    review_reason="proxy_reasonable",
                    comment="accepted baseline proxy",
                    created_at="2026-06-01T10:15:00",
                    applied_result=AppliedResultCommand(
                        applied_value="12300",
                        applied_unit="kWh",
                        applied_policy="ACCEPT_PROXY",
                        applied_by="admin@local",
                        applied_at="2026-06-01T10:16:00",
                    ),
                ),
            )

        assert session.query(AnalysisReviewEvent).count() == 0
        assert [row.applied_id for row in session.query(AnalysisAppliedResult).all()] == [
            "APP-cccccccccccccccc"
        ]


def test_request_evidence_does_not_allow_applied_result():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        command_service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        with pytest.raises(InvalidAnalysisReviewTransition, match="REQUEST_EVIDENCE does not allow applied result"):
            command_service.resolve_review_item(
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                command=ResolveReviewItemCommand(
                    reviewer_id="admin@local",
                    action="REQUEST_EVIDENCE",
                    review_status="NEEDS_EVIDENCE",
                    resolution_status="RFI_PENDING",
                    review_reason="supplier evidence required",
                    comment="need meter backup",
                    created_at="2026-06-01T10:15:00",
                    applied_result=AppliedResultCommand(
                        applied_value="12300",
                        applied_unit="kWh",
                        applied_policy="ACCEPT_PROXY",
                        applied_by="admin@local",
                        applied_at="2026-06-01T10:16:00",
                    ),
                ),
            )

        assert session.query(AnalysisReviewEvent).count() == 0
        assert session.query(AnalysisAppliedResult).count() == 0


def test_analysis_review_command_service_rejects_mismatched_resolution_for_action():
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        command_service = AnalysisReviewCommandService(session, bundle_id="anomaly_mvp_v1_seed_1")

        with pytest.raises(
            InvalidAnalysisReviewTransition,
            match="REQUEST_EVIDENCE requires NEEDS_EVIDENCE/RFI_PENDING",
        ):
            command_service.resolve_review_item(
                analysis_run_id="AR-0002",
                queue_item_id="RQ-0005",
                command=ResolveReviewItemCommand(
                    reviewer_id="admin@local",
                    action="REQUEST_EVIDENCE",
                    review_status="NEEDS_EVIDENCE",
                    resolution_status="RESOLVED",
                    review_reason="supplier evidence required",
                    comment="need meter backup",
                    created_at="2026-06-01T10:15:00",
                ),
            )

        assert session.query(AnalysisReviewEvent).count() == 0
        assert session.query(AnalysisAppliedResult).count() == 0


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


def assert_runtime_id(value: str, prefix: str) -> None:
    assert re.fullmatch(rf"{prefix}-[0-9a-f]{{16}}", value)
