import json
from datetime import datetime

from database.models import ValidationLog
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

    restored = ReviewQueueService.from_validation_log(log)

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
