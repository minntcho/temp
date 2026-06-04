import json

from database.models import ValidationLog
from services.review_queue_service import ReviewQueueService


def test_build_mock_review_items_routes_material_and_numeric_fields():
    payload = {
        "rawInputMaterial": "铝板",
        "totalFactoryPower": 12000,
    }

    items = ReviewQueueService.build_mock_review_items(payload)

    assert [item["field_path"] for item in items] == [
        "activity_data.raw_input",
        "activity_data.total_power",
    ]
    assert items[0]["decision"] == "mapped_candidate"
    assert items[0]["candidate_json"][0]["entity_id"] == "MAT_ALUMINUM_SHEET"
    assert items[0]["candidate_json"][0]["matched_alias"] == "铝板"
    assert items[0]["confidence"] == 1.0
    assert items[1]["decision"] == "numeric_outlier"
    assert items[1]["engine"] == "sklearn"


def test_build_mock_review_items_marks_unknown_material_without_evidence():
    payload = {
        "rawInputMaterial": "高导热复合片",
        "totalFactoryPower": 12,
    }

    items = ReviewQueueService.build_mock_review_items(payload)

    assert len(items) == 1
    assert items[0]["decision"] == "evidence_required"
    assert items[0]["candidate_json"] == []
    assert "증빙" in items[0]["rfi_template_draft"]


def test_validation_log_keeps_full_review_item_payload_in_text_field():
    review_item = ReviewQueueService.build_mock_review_items(
        {"rawInputMaterial": "알미늄 판넬", "totalFactoryPower": 12}
    )[0]

    log = ReviewQueueService.to_validation_log(sub_id=123, review_item=review_item)

    assert isinstance(log, ValidationLog)
    assert log.sub_id == 123
    assert log.raw_input == "알미늄 판넬"
    assert log.status == "OPEN"
    restored = json.loads(log.rfi_template_draft)
    assert restored["decision"] == "mapped_candidate"
    assert restored["candidate_json"][0]["entity_id"] == "MAT_ALUMINUM_SHEET"


def test_validation_log_preserves_analysis_runtime_bridge_keys():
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

    log = ReviewQueueService.to_validation_log(sub_id=456, review_item=review_item)

    assert log.analysis_run_id == "AR-0002"
    assert log.queue_item_id == "RQ-0005"
    assert log.synthetic_bundle_id == "anomaly_mvp_v1_seed_1"

    restored = ReviewQueueService.legacy_flat_from_validation_log(log)

    assert restored["analysis_run_id"] == "AR-0002"
    assert restored["queue_item_id"] == "RQ-0005"
    assert restored["synthetic_bundle_id"] == "anomaly_mvp_v1_seed_1"
