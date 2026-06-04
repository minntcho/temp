import json
from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.connection import Base
from database.models import (
    AnalysisReviewEvent,
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
    ValidationLog,
)
from services.review_queue_projection_service import (
    REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
    ReviewQueueProjectionService,
)
from services.review_queue_service import ReviewQueueService
from services.review_runtime_context_service import ReviewRuntimeLink


def test_review_queue_projection_separates_runtime_and_legacy_sections():
    review_item = {
        "field_path": "activity_data.raw_input",
        "field_label": "Material",
        "raw_value": "mystery laminate",
        "normalized_value": "UNKNOWN",
        "engine": "sklearn",
        "decision": "evidence_required",
        "candidate_json": [],
        "confidence": 0.12,
        "ai_status": "not_run",
        "admin_action": "request_evidence",
    }
    log = ValidationLog(
        log_id=123,
        sub_id=10,
        raw_input="mystery laminate",
        ai_suggestion="evidence_required",
        rfi_template_draft=json.dumps(review_item, sort_keys=True),
        status="OPEN",
        synthetic_bundle_id="legacy_bundle",
        analysis_run_id="AR-LEGACY",
        queue_item_id="RQ-LEGACY",
        created_at=datetime(2026, 6, 1, 12, 30, 0),
    )
    runtime_link = ReviewRuntimeLink(
        sub_id=10,
        activity_id=55,
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
        initial_result_id="IAR-0001",
        field_path="activity_data.raw_input",
        legacy_validation_log_id=123,
        source="pcf_runtime",
    )

    projection = ReviewQueueProjectionService.from_validation_log(
        log,
        runtime_link=runtime_link,
    )

    assert projection["identity"] == {
        "review_item_id": "legacy:123",
        "legacy_validation_log_id": 123,
        "source": "legacy_validation_log",
        "projection_schema_version": REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
    }
    assert projection["runtime_ref"] == {
        "synthetic_bundle_id": "pcf_runtime",
        "analysis_run_id": "AR-0001",
        "queue_item_id": "RQ-0001",
        "initial_result_id": "IAR-0001",
    }
    assert projection["target"] == {
        "sub_id": 10,
        "activity_id": 55,
        "field_path": "activity_data.raw_input",
        "field_label": "Material",
    }
    assert projection["observation"]["decision"] == "evidence_required"
    assert projection["runtime_status"] == {}
    assert projection["legacy_bridge"] == {
        "legacy_validation_log_id": 123,
        "bridge_status": "OPEN",
        "queue_status": "OPEN",
        "source": "validation_log",
        "deprecated": True,
    }
    assert projection["projection_meta"] == {
        "schema_version": REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
        "payload_source": "validation_log_rfi_template_draft",
        "created_at": "2026-06-01T12:30:00",
    }


def test_review_queue_service_keeps_legacy_flat_response_through_projection_adapter():
    review_item = {
        "field_path": "activity_data.total_power",
        "raw_value": 12000,
        "engine": "sklearn",
        "decision": "numeric_outlier",
        "candidate_json": [],
        "confidence": 0.87,
        "analysis_run_id": "AR-0002",
        "queue_item_id": "RQ-0005",
        "synthetic_bundle_id": "anomaly_mvp_v1_seed_1",
    }
    log = ValidationLog(
        log_id=456,
        sub_id=20,
        raw_input="12000",
        ai_suggestion="numeric_outlier",
        rfi_template_draft=json.dumps(review_item, sort_keys=True),
        status="CLOSED",
        synthetic_bundle_id="anomaly_mvp_v1_seed_1",
        analysis_run_id="AR-0002",
        queue_item_id="RQ-0005",
    )

    restored = ReviewQueueService.legacy_flat_from_validation_log(log)

    assert restored["review_item_id"] == 456
    assert restored["sub_id"] == 20
    assert restored["queue_status"] == "CLOSED"
    assert restored["bridge_status"] == "CLOSED"
    assert restored["bridge_status_source"] == "validation_log"
    assert restored["analysis_run_id"] == "AR-0002"
    assert restored["queue_item_id"] == "RQ-0005"
    assert restored["synthetic_bundle_id"] == "anomaly_mvp_v1_seed_1"
    assert restored["decision"] == "numeric_outlier"
    assert "_projection_schema_version" not in restored


def test_review_queue_projection_can_build_from_runtime_link_without_validation_log():
    session = make_session()
    add_runtime_projection_rows(session, include_review_event=True)
    session.commit()
    runtime_link = ReviewRuntimeLink(
        sub_id=10,
        activity_id=55,
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
        initial_result_id="IAR-0001",
        field_path="activity_data.total_power",
        source="pcf_runtime",
    )

    projection = ReviewQueueProjectionService.from_runtime_link(session, runtime_link)

    assert projection["identity"] == {
        "review_item_id": "runtime:pcf_runtime:AR-0001:RQ-0001",
        "legacy_validation_log_id": None,
        "source": "analysis_review_queue_item",
        "projection_schema_version": REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
    }
    assert projection["runtime_ref"] == {
        "synthetic_bundle_id": "pcf_runtime",
        "analysis_run_id": "AR-0001",
        "queue_item_id": "RQ-0001",
        "initial_result_id": "IAR-0001",
    }
    assert projection["target"] == {
        "sub_id": 10,
        "activity_id": 55,
        "field_path": "activity_data.total_power",
        "field_label": None,
    }
    assert projection["observation"] == {
        "field_path": "activity_data.total_power",
        "raw_value": "12000",
        "normalized_value": "12000",
        "engine": "analysis_runtime",
        "decision": "numeric_outlier",
        "candidate_json": [],
        "confidence": 0.87,
        "ai_status": "not_run",
        "auto_status": "AUTO_SUSPECTED",
        "severity": "HIGH",
        "item_type": "ANOMALY_REVIEW",
        "target_type": "activity_data",
        "target_id": "ACT-55:activity_data.total_power",
    }
    assert projection["runtime_status"] == {
        "review_status": "HUMAN_CONFIRMED",
        "resolution_status": "RESOLVED",
        "source": "analysis_review_event_projection",
    }
    assert projection["legacy_bridge"] == {
        "legacy_validation_log_id": None,
        "bridge_status": None,
        "queue_status": None,
        "source": None,
        "deprecated": True,
    }
    assert projection["projection_meta"] == {
        "schema_version": REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
        "payload_source": "analysis_runtime_initial_result",
        "created_at": "2026-06-01T10:00:01",
    }


def test_review_queue_projection_rejects_runtime_link_initial_result_mismatch():
    session = make_session()
    add_runtime_projection_rows(session, include_other_initial_result=True)
    session.commit()
    runtime_link = ReviewRuntimeLink(
        sub_id=10,
        activity_id=55,
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
        initial_result_id="IAR-OTHER",
        field_path="activity_data.total_power",
        source="pcf_runtime",
    )

    try:
        ReviewQueueProjectionService.from_runtime_link(session, runtime_link)
    except ValueError as exc:
        assert "initial_result_id mismatch" in str(exc)
    else:
        raise AssertionError("expected initial_result_id mismatch")


def add_runtime_projection_rows(
    session,
    *,
    include_review_event: bool = False,
    include_other_initial_result: bool = False,
) -> None:
    session.add_all(
        [
            AnalysisRun(
                synthetic_bundle_id="pcf_runtime",
                analysis_run_id="AR-0001",
                artifact_run_id="pcf-submission-10",
                profile_name="pcf_submission",
                input_source="pcf_calculate",
                started_at="2026-06-01T10:00:00",
                finished_at="2026-06-01T10:00:00",
                status="COMPLETED",
            ),
            InitialAnalysisResult(
                synthetic_bundle_id="pcf_runtime",
                initial_result_id="IAR-0001",
                analysis_run_id="AR-0001",
                target_type="activity_data",
                target_id="ACT-55:activity_data.total_power",
                raw_value="12000",
                normalized_value="12000",
                metric="activity_data.total_power",
                auto_status="AUTO_SUSPECTED",
                score=0.87,
                severity="HIGH",
                reason_code="numeric_outlier",
                proxy_used=False,
                proxy_value=None,
                proxy_reason=None,
                created_at="2026-06-01T10:00:00",
            ),
            AnalysisReviewQueueItem(
                synthetic_bundle_id="pcf_runtime",
                queue_item_id="RQ-0001",
                analysis_run_id="AR-0001",
                initial_result_id="IAR-0001",
                target_type="activity_data",
                target_id="ACT-55:activity_data.total_power",
                item_type="ANOMALY_REVIEW",
                auto_status="AUTO_SUSPECTED",
                review_status="UNREVIEWED",
                resolution_status="OPEN",
                assigned_to=None,
                created_at="2026-06-01T10:00:01",
            ),
        ]
    )
    if include_other_initial_result:
        session.add(
            InitialAnalysisResult(
                synthetic_bundle_id="pcf_runtime",
                initial_result_id="IAR-OTHER",
                analysis_run_id="AR-0001",
                target_type="activity_data",
                target_id="ACT-55:activity_data.raw_input",
                raw_value="steel",
                normalized_value="steel",
                metric="activity_data.raw_input",
                auto_status="AUTO_WATCH",
                score=0.12,
                severity="MEDIUM",
                reason_code="mapped_candidate",
                proxy_used=False,
                proxy_value=None,
                proxy_reason=None,
                created_at="2026-06-01T10:00:00",
            )
        )
    if include_review_event:
        session.add(
            AnalysisReviewEvent(
                synthetic_bundle_id="pcf_runtime",
                review_event_id="REV-0001",
                analysis_run_id="AR-0001",
                queue_item_id="RQ-0001",
                reviewer_id="buyer-admin@local",
                action="ACCEPT_OBSERVED",
                review_status="HUMAN_CONFIRMED",
                resolution_status="RESOLVED",
                review_reason="looks reasonable",
                comment=None,
                created_at="2026-06-01T10:05:00",
            )
        )


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()
