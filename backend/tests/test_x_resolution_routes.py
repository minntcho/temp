from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base, get_db
from database.models import ActivityData, Submission, ValidationLog, XResolutionTask
from main import app
from routes.auth import get_current_user
from services.analysis_runtime_service import AnalysisRuntimeService
from services.review_queue_projection_service import ReviewQueueProjectionService
from services.review_queue_service import ReviewQueueService
from services.x_resolution_service import (
    X_RESOLUTION_INPUT_SNAPSHOT_SCHEMA_VERSION,
    XResolutionService,
    packet_hash,
    stored_packet_input_snapshot,
)


def test_x_resolution_tasks_route_lists_pending_material_tasks():
    session = make_session()
    seeded_task = seed_material_x_resolution_task(session)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get("/api/x-resolution/tasks")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert_runtime_id(seeded_task.task_id, "XRT")
    assert_runtime_id(seeded_task.analysis_run_id, "AR")
    assert_runtime_id(seeded_task.queue_item_id, "RQ")
    assert response.json() == {
        "items": [
            {
                "synthetic_bundle_id": "pcf_runtime",
                "task_id": seeded_task.task_id,
                "x_type": "material",
                "raw_value": "mystery laminate",
                "target_governance_id_type": "material_id",
                "program_status": "failed",
                "failure_reason": "evidence_required",
                "candidate_count": 0,
                "ai_recommendation": "recommended",
                "ai_request_status": "not_requested",
                "review_status": "pending",
                "apply_status": "not_applied",
                "impact_level": "medium",
                "analysis_run_id": seeded_task.analysis_run_id,
                "queue_item_id": seeded_task.queue_item_id,
                "validation_log_id": 1,
                "created_at": "2026-06-01T10:00:00",
            }
        ]
    }


def test_x_resolution_packet_route_builds_material_decision_packet():
    session = make_session()
    seeded_task = seed_material_x_resolution_task(session)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/x-resolution/tasks/{seeded_task.task_id}/packet?bundle_id=pcf_runtime")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    packet = response.json()
    assert len(packet["packet_hash"]) == 64
    assert packet["task"]["task_id"] == seeded_task.task_id
    assert packet["task"]["x_type"] == "material"
    assert packet["raw_input"] == {
        "raw_value": "mystery laminate",
        "source_column": "activity_data.raw_input",
        "source_system": "pcf_calculate",
    }
    assert packet["program_resolver"] == {
        "program_status": "failed",
        "failure_reason": "evidence_required",
        "candidate_count": 0,
        "ai_recommendation": "recommended",
    }
    assert packet["analysis_queue_item"]["queue_item_id"] == seeded_task.queue_item_id
    assert packet["analysis_queue_item"]["review_status"] == "UNREVIEWED"
    assert_runtime_id(packet["initial_result"]["initial_result_id"], "IAR")
    assert packet["initial_result"]["raw_value"] == "mystery laminate"
    assert packet["review_item"]["field_path"] == "activity_data.raw_input"
    assert packet["review_item"]["admin_action"] == "request_evidence"
    assert packet["candidates"] == []
    assert packet["allowed_actions"] == [
        "match_existing_governance_id",
        "register_alias",
        "create_new_governance_candidate",
        "request_evidence",
        "reject",
        "keep_proxy",
    ]


def test_material_x_resolution_task_stores_packet_input_snapshot():
    session = make_session()
    seeded_task = seed_material_x_resolution_task(session)

    task = session.query(XResolutionTask).one()
    snapshot = stored_packet_input_snapshot(task)

    assert task.input_snapshot_schema_version == X_RESOLUTION_INPUT_SNAPSHOT_SCHEMA_VERSION
    assert task.input_snapshot_json is not None
    assert snapshot is not None
    assert task.input_snapshot_hash_sha256 == packet_hash(snapshot)
    assert snapshot["task"]["task_id"] == seeded_task.task_id
    assert snapshot["task"]["validation_log_id"] == 1
    assert "ai_request_status" not in snapshot["task"]
    assert "review_status" not in snapshot["task"]
    assert "apply_status" not in snapshot["task"]
    assert snapshot["raw_input"] == {
        "raw_value": "mystery laminate",
        "source_column": "activity_data.raw_input",
        "source_system": "pcf_calculate",
    }
    assert snapshot["review_item"]["field_path"] == "activity_data.raw_input"
    assert snapshot["review_item"]["raw_value"] == "mystery laminate"
    assert snapshot["candidates"] == []


def test_material_x_resolution_task_creation_uses_review_items_without_bridge_projection(monkeypatch):
    session = make_session()
    payload = {
        "reporting_month": "2026-06",
        "rawInputMaterial": "mystery laminate",
        "totalFactoryPower": 12000,
    }
    submission = Submission(company_id=101, reporting_month="2026-06", workflow_status="SUBMITTED")
    session.add(submission)
    session.flush()
    activity = ActivityData(
        sub_id=submission.sub_id,
        raw_input=payload["rawInputMaterial"],
        normalized_material="UNKNOWN",
        raw_input_data=100.0,
        total_power=payload["totalFactoryPower"],
    )
    session.add(activity)
    session.flush()
    review_items = ReviewQueueService.build_mock_review_items(payload)
    AnalysisRuntimeService.create_for_pcf_submission(
        session,
        submission=submission,
        activity=activity,
        payload=payload,
        review_items=review_items,
    )
    validation_logs = ReviewQueueService.create_review_logs(
        session,
        submission.sub_id,
        review_items=review_items,
    )
    session.flush()

    def fail_legacy_flat_from_validation_log(*args, **kwargs):
        raise AssertionError("runtime X-resolution task creation must not read bridge payload")

    monkeypatch.setattr(
        ReviewQueueProjectionService,
        "legacy_flat_from_validation_log",
        fail_legacy_flat_from_validation_log,
    )

    tasks = XResolutionService.create_material_tasks_for_review_items(
        session,
        review_items,
        validation_logs=validation_logs,
    )

    assert len(tasks) == 1
    assert tasks[0].raw_value == "mystery laminate"
    assert tasks[0].validation_log_id == validation_logs[0].log_id
    assert tasks[0].input_snapshot_hash_sha256 == packet_hash(stored_packet_input_snapshot(tasks[0]))


def test_x_resolution_packet_route_prefers_stored_snapshot_after_bridge_payload_changes():
    session = make_session()
    seed_material_x_resolution_task(session)
    task = session.query(XResolutionTask).one()
    original_hash = task.input_snapshot_hash_sha256
    validation_log = session.query(ValidationLog).filter(ValidationLog.log_id == task.validation_log_id).one()
    validation_log.rfi_template_draft = json.dumps(
        {
            "field_path": "legacy.mutated",
            "raw_value": "changed material",
            "candidate_json": [{"entity_id": "MAT_CHANGED"}],
            "admin_action": "mutated",
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    session.commit()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/x-resolution/tasks/{task.task_id}/packet?bundle_id=pcf_runtime")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    packet = response.json()
    assert packet["packet_hash"] == original_hash
    assert packet["raw_input"] == {
        "raw_value": "mystery laminate",
        "source_column": "activity_data.raw_input",
        "source_system": "pcf_calculate",
    }
    assert packet["review_item"]["field_path"] == "activity_data.raw_input"
    assert packet["review_item"]["raw_value"] == "mystery laminate"
    assert packet["candidates"] == []


def test_x_resolution_packet_route_rejects_unsnapshotted_legacy_tasks():
    session = make_session()
    seed_material_x_resolution_task(session)
    task = session.query(XResolutionTask).one()
    task.input_snapshot_schema_version = None
    task.input_snapshot_json = None
    task.input_snapshot_hash_sha256 = None
    validation_log = session.query(ValidationLog).filter(ValidationLog.log_id == task.validation_log_id).one()
    validation_log.rfi_template_draft = json.dumps(
        {
            "field_path": "legacy.changed",
            "raw_value": "legacy material",
            "candidate_json": [{"entity_id": "MAT_LEGACY"}],
            "admin_action": "legacy_action",
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    session.commit()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/x-resolution/tasks/{task.task_id}/packet?bundle_id=pcf_runtime")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "x resolution packet snapshot required" in response.json()["detail"]


def test_ai_assist_request_route_records_requester_and_marks_task_queued():
    session = make_session()
    seeded_task = seed_material_x_resolution_task(session)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/x-resolution/tasks/{seeded_task.task_id}/ai-assist-requests?bundle_id=pcf_runtime",
            json={"purpose": "new_governance_candidate_packet"},
        )
        tasks_response = client.get("/api/x-resolution/tasks?bundle_id=pcf_runtime")
        packet_response = client.get(f"/api/x-resolution/tasks/{seeded_task.task_id}/packet?bundle_id=pcf_runtime")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    payload = response.json()
    assert_runtime_id(payload["request_id"], "AIR")
    assert payload["task_id"] == seeded_task.task_id
    assert payload["target_type"] == "x_resolution_task"
    assert payload["purpose"] == "new_governance_candidate_packet"
    assert payload["requested_by"] == "buyer-admin@local"
    assert payload["status"] == "queued"
    assert payload["model_version"] == "not_assigned"
    assert payload["prompt_version"] == "x_resolution_packet:v1"
    assert len(payload["input_snapshot_id"]) == 64
    assert payload["input_snapshot_id"] == session.query(XResolutionTask).one().input_snapshot_hash_sha256
    assert tasks_response.json()["items"][0]["ai_request_status"] == "queued"
    packet = packet_response.json()
    assert packet["packet_hash"] == payload["input_snapshot_id"]
    assert packet["ai_assist_requests"] == [payload]


def test_ai_assist_result_route_records_result_without_deciding_task():
    session = make_session()
    seeded_task = seed_material_x_resolution_task(session)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)
    result_payload = {
        "recommended_action": "recommend_request_evidence",
        "candidate_ranking": [],
        "evidence_backed_findings": [
            {
                "finding": "Supplier evidence describes a thermal conductive composite sheet.",
                "evidence_id": "DOC-991",
            }
        ],
        "inferences": ["It may require a new material governance candidate."],
        "missing_information": ["MSDS", "Supplier material code"],
        "rfi_draft": "Please provide the MSDS, TDS, and supplier material code.",
        "warnings": ["AI output is assistive and does not finalize material_id."],
    }

    try:
        request_response = client.post(
            f"/api/x-resolution/tasks/{seeded_task.task_id}/ai-assist-requests?bundle_id=pcf_runtime",
            json={"purpose": "new_governance_candidate_packet"},
        )
        request_id = request_response.json()["request_id"]
        result_response = client.post(
            f"/api/x-resolution/ai-assist-requests/{request_id}/result?bundle_id=pcf_runtime",
            json=result_payload,
        )
        tasks_response = client.get("/api/x-resolution/tasks?bundle_id=pcf_runtime")
        packet_response = client.get(f"/api/x-resolution/tasks/{seeded_task.task_id}/packet?bundle_id=pcf_runtime")
    finally:
        app.dependency_overrides.clear()

    assert request_response.status_code == 201
    assert result_response.status_code == 201
    result = result_response.json()
    assert_runtime_id(result["result_id"], "AIRR")
    assert result["request_id"] == request_id
    assert result["task_id"] == seeded_task.task_id
    assert result["recommended_action"] == "recommend_request_evidence"
    assert result["candidate_ranking"] == []
    assert result["evidence_backed_findings"] == result_payload["evidence_backed_findings"]
    assert result["inferences"] == result_payload["inferences"]
    assert result["missing_information"] == result_payload["missing_information"]
    assert result["rfi_draft"] == result_payload["rfi_draft"]
    assert result["warnings"] == result_payload["warnings"]

    task = tasks_response.json()["items"][0]
    assert task["ai_request_status"] == "succeeded"
    assert task["review_status"] == "pending"
    assert task["apply_status"] == "not_applied"

    packet = packet_response.json()
    assert packet["ai_assist_requests"][0]["status"] == "succeeded"
    assert packet["ai_assist_results"] == [result]


def seed_material_x_resolution_task(session):
    payload = {
        "reporting_month": "2026-06",
        "rawInputMaterial": "mystery laminate",
        "totalFactoryPower": 12000,
    }
    submission = Submission(
        company_id=101,
        reporting_month="2026-06",
        workflow_status="SUBMITTED",
        total_tco2eq=42.0,
    )
    session.add(submission)
    session.flush()

    activity = ActivityData(
        sub_id=submission.sub_id,
        raw_input=payload["rawInputMaterial"],
        normalized_material="UNKNOWN",
        raw_input_data=100.0,
        total_power=payload["totalFactoryPower"],
    )
    session.add(activity)
    session.flush()

    review_items = ReviewQueueService.build_mock_review_items(payload)
    AnalysisRuntimeService.create_for_pcf_submission(
        session,
        submission=submission,
        activity=activity,
        payload=payload,
        review_items=review_items,
    )
    validation_logs = ReviewQueueService.create_review_logs(
        session,
        submission.sub_id,
        review_items=review_items,
    )
    session.flush()
    for log in validation_logs:
        log.created_at = log.created_at.replace(year=2026, month=6, day=1, hour=10, minute=0, second=0, microsecond=0)
    XResolutionService.create_material_tasks_for_review_items(
        session,
        review_items,
        validation_logs=validation_logs,
    )
    session.commit()
    return session.query(XResolutionTask).one()


def assert_runtime_id(value: str, prefix: str) -> None:
    assert re.fullmatch(rf"{prefix}-[0-9a-f]{{16}}", value)


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def fake_buyer_user():
    class Company:
        tier_level = 0

    class User:
        user_id = 1
        email = "buyer-admin@local"
        company_id = 101
        company = Company()

    return User()
