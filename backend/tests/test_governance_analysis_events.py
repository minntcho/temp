from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base, get_db
from database.models import (
    ActivityData,
    AnalysisAppliedResult,
    AnalysisReviewEvent,
    AnalysisReviewQueueItem,
    AnalysisRun,
    AuditTrail,
    InitialAnalysisResult,
    Submission,
    SubmissionAnalysisQueueLink,
    ValidationLog,
)
from routes.auth import get_current_user
from routes.governance import router
from services.analysis_db_service import AnalysisDbReadService
from services.analysis_review_command_service import AnalysisReviewCommandService
from services.analysis_runtime_service import AnalysisRuntimeService
from services.governance_service import GovernanceService
from services.integrity_commit_service import (
    COMMIT_PAYLOAD_SCHEMA_VERSION,
    COMMIT_PAYLOAD_SCHEMA_VERSION_V1,
    COMMIT_PAYLOAD_SCHEMA_VERSION_V2,
    build_committed_payload,
    canonical_hash,
    canonical_json,
    verify_stored_snapshot_integrity,
)
from services.review_queue_projection_service import ReviewQueueProjectionService
from services.review_queue_service import ReviewQueueService
from services.review_runtime_context_service import ReviewRuntimeContextService


def test_governance_approve_resolves_linked_analysis_review_items():
    session = make_session()
    submission = create_pcf_runtime_submission(session)

    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )

    links = runtime_links_for_submission(session, submission)
    material_link, power_link = links

    events = session.query(AnalysisReviewEvent).all()
    assert len(events) == 2
    for event in events:
        assert_runtime_id(event.review_event_id, "REV")
    assert {event.synthetic_bundle_id for event in events} == {"pcf_runtime"}
    assert {event.analysis_run_id for event in events} == {material_link.analysis_run_id}
    assert {event.queue_item_id for event in events} == {link.queue_item_id for link in links}
    assert {event.reviewer_id for event in events} == {"buyer-admin@local"}
    assert {event.action for event in events} == {"APPROVE_SUBMISSION"}
    assert {event.review_status for event in events} == {"HUMAN_CONFIRMED"}
    assert {event.resolution_status for event in events} == {"RESOLVED"}
    assert {event.review_reason for event in events} == {"submission_approved"}

    applied_results = session.query(AnalysisAppliedResult).all()
    assert len(applied_results) == 2
    for result in applied_results:
        assert_runtime_id(result.applied_id, "APP")
    assert {result.synthetic_bundle_id for result in applied_results} == {"pcf_runtime"}
    assert {result.analysis_run_id for result in applied_results} == {material_link.analysis_run_id}
    assert {result.queue_item_id for result in applied_results} == {link.queue_item_id for link in links}
    assert {result.applied_policy for result in applied_results} == {"ACCEPT_INITIAL"}
    assert {result.applied_by for result in applied_results} == {"buyer-admin@local"}

    applied_by_queue = {result.queue_item_id: result for result in applied_results}
    assert applied_by_queue[material_link.queue_item_id].applied_value == "mystery laminate"
    assert applied_by_queue[material_link.queue_item_id].applied_unit == ""
    assert applied_by_queue[power_link.queue_item_id].applied_value == "12000.0"
    assert applied_by_queue[power_link.queue_item_id].applied_unit == "MWh"

    service = AnalysisDbReadService(session, bundle_id="pcf_runtime")
    queue_items = service.list_review_queue_items(material_link.analysis_run_id)
    assert {item["review_status"] for item in queue_items} == {"HUMAN_CONFIRMED"}
    assert {item["resolution_status"] for item in queue_items} == {"RESOLVED"}

    material_comparison = service.get_review_queue_comparison(material_link.analysis_run_id, material_link.queue_item_id)
    assert material_comparison["initial_value"] == "mystery laminate"
    assert material_comparison["final_value"] == "mystery laminate"
    assert material_comparison["applied_policy"] == "ACCEPT_INITIAL"
    assert material_comparison["difference_type"] == "NO_VALUE_CHANGE"

    power_comparison = service.get_review_queue_comparison(power_link.analysis_run_id, power_link.queue_item_id)
    assert power_comparison["initial_value"] == "12000.0"
    assert power_comparison["final_value"] == "12000.0"
    assert power_comparison["applied_policy"] == "ACCEPT_INITIAL"
    assert power_comparison["difference_type"] == "NO_VALUE_CHANGE"


def test_approve_submission_writes_audit_trail_commit_payload_without_audit_log_mirror():
    session = make_session()
    submission = create_pcf_runtime_submission(session)

    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )

    links = runtime_links_for_submission(session, submission)
    applied_results = applied_results_for_links(session, links)
    audit_trail = session.query(AuditTrail).filter(AuditTrail.sub_id == submission.sub_id).one()
    payload = json.loads(audit_trail.snapshot_json)
    assert payload["schema_version"] == COMMIT_PAYLOAD_SCHEMA_VERSION
    assert payload["submission"] == {
        "sub_id": submission.sub_id,
        "company_id": 101,
        "product_id": None,
        "reporting_month": "2026-06",
        "submission_type": "ACTIVITY",
        "workflow_status": "ACCEPTED",
        "total_tco2eq": 42.0,
    }
    assert payload["activity_data"] == [
        {
            "act_id": 1,
            "raw_input": "mystery laminate",
            "normalized_material": "UNKNOWN",
            "raw_input_data": 100.0,
            "total_power": 12000.0,
            "total_lng": None,
            "allocated_ratio": None,
        }
    ]
    assert payload["applied_factors"]["electricity_kr"] == 0.45
    review_trace = payload["review_trace"]
    assert review_trace["canonical"]["runtime_links"] == [
        {
            "synthetic_bundle_id": link.synthetic_bundle_id,
            "analysis_run_id": link.analysis_run_id,
            "queue_item_id": link.queue_item_id,
            "initial_result_id": link.initial_result_id,
        }
        for link in links
    ]
    assert review_trace["canonical"]["applied_results"] == [
        {
            "synthetic_bundle_id": result.synthetic_bundle_id,
            "applied_id": result.applied_id,
            "review_event_id": result.review_event_id,
            "analysis_run_id": result.analysis_run_id,
            "queue_item_id": result.queue_item_id,
            "initial_result_id": result.initial_result_id,
            "applied_value": result.applied_value,
            "applied_unit": result.applied_unit,
            "applied_policy": result.applied_policy,
        }
        for result in applied_results
    ]
    for result in applied_results:
        assert_runtime_id(result.applied_id, "APP")
        assert_runtime_id(result.review_event_id, "REV")
    events_by_id = {event.review_event_id: event for event in session.query(AnalysisReviewEvent).all()}
    assert review_trace["record"]["review_events"] == [
        {
            "synthetic_bundle_id": event.synthetic_bundle_id,
            "review_event_id": event.review_event_id,
            "analysis_run_id": event.analysis_run_id,
            "queue_item_id": event.queue_item_id,
            "action": event.action,
            "review_status": event.review_status,
            "resolution_status": event.resolution_status,
        }
        for event in (events_by_id[result.review_event_id] for result in applied_results)
    ]
    assert review_trace["legacy_bridge"] == {
        "validation_log_ids": [1, 2],
        "deprecated": True,
    }
    assert audit_trail.payload_hash_sha256 == canonical_hash(payload)
    assert json.loads(audit_trail.applied_ef) == payload["applied_factors"]


def test_commit_payload_v2_orders_applied_results_by_applied_time_before_random_id():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    link = runtime_links_for_submission(session, submission)[0]
    older_event = AnalysisReviewEvent(
        synthetic_bundle_id=link.synthetic_bundle_id,
        review_event_id="REV-ffffffffffffffff",
        analysis_run_id=link.analysis_run_id,
        queue_item_id=link.queue_item_id,
        reviewer_id="buyer-admin@local",
        action="APPROVE_SUBMISSION",
        review_status="HUMAN_CONFIRMED",
        resolution_status="RESOLVED",
        review_reason="submission_approved",
        comment="",
        created_at="2026-06-01T10:00:00",
    )
    newer_event = AnalysisReviewEvent(
        synthetic_bundle_id=link.synthetic_bundle_id,
        review_event_id="REV-0000000000000001",
        analysis_run_id=link.analysis_run_id,
        queue_item_id=link.queue_item_id,
        reviewer_id="buyer-admin@local",
        action="APPROVE_SUBMISSION",
        review_status="HUMAN_CONFIRMED",
        resolution_status="RESOLVED",
        review_reason="submission_approved",
        comment="",
        created_at="2026-06-01T10:01:00",
    )
    session.add_all([older_event, newer_event])
    session.add_all(
        [
            AnalysisAppliedResult(
                synthetic_bundle_id=link.synthetic_bundle_id,
                applied_id="APP-ffffffffffffffff",
                review_event_id=older_event.review_event_id,
                analysis_run_id=link.analysis_run_id,
                queue_item_id=link.queue_item_id,
                initial_result_id=link.initial_result_id,
                applied_value="mystery laminate",
                applied_unit="",
                applied_policy="ACCEPT_INITIAL",
                applied_by="buyer-admin@local",
                applied_at="2026-06-01T10:00:00",
            ),
            AnalysisAppliedResult(
                synthetic_bundle_id=link.synthetic_bundle_id,
                applied_id="APP-0000000000000001",
                review_event_id=newer_event.review_event_id,
                analysis_run_id=link.analysis_run_id,
                queue_item_id=link.queue_item_id,
                initial_result_id=link.initial_result_id,
                applied_value="mystery laminate",
                applied_unit="",
                applied_policy="ACCEPT_INITIAL",
                applied_by="buyer-admin@local",
                applied_at="2026-06-01T10:01:00",
            ),
        ]
    )
    session.commit()

    payload = build_committed_payload(
        session,
        submission.sub_id,
        schema_version=COMMIT_PAYLOAD_SCHEMA_VERSION_V2,
    )

    assert [
        row["applied_id"]
        for row in payload["review_trace"]["canonical"]["applied_results"]
    ] == ["APP-ffffffffffffffff", "APP-0000000000000001"]
    assert [
        row["review_event_id"]
        for row in payload["review_trace"]["record"]["review_events"]
    ] == ["REV-ffffffffffffffff", "REV-0000000000000001"]


def test_commit_payload_review_trace_keeps_legacy_validation_log_ids_through_context():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    unlinked_log = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="legacy-only",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
    )
    session.add(unlinked_log)
    session.commit()

    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )

    links = runtime_links_for_submission(session, submission)
    applied_result_ids = [result.applied_id for result in session.query(AnalysisAppliedResult).all()]
    audit_trail = session.query(AuditTrail).filter(AuditTrail.sub_id == submission.sub_id).one()
    payload = json.loads(audit_trail.snapshot_json)

    assert payload["review_trace"]["legacy_bridge"] == {
        "validation_log_ids": [1, 2, unlinked_log.log_id],
        "deprecated": True,
    }
    assert [row["queue_item_id"] for row in payload["review_trace"]["canonical"]["runtime_links"]] == [
        link.queue_item_id for link in links
    ]
    trace_applied_ids = [
        row["applied_id"]
        for row in payload["review_trace"]["canonical"]["applied_results"]
    ]
    assert set(trace_applied_ids) == set(applied_result_ids)
    for applied_id in trace_applied_ids:
        assert_runtime_id(applied_id, "APP")
    assert audit_trail.payload_hash_sha256 == canonical_hash(payload)


def test_verify_integrity_uses_audit_trail_commit_payload_without_mutation():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )

    result = GovernanceService.verify_integrity(session, submission.sub_id)

    assert result["is_tampered"] is False
    assert result["integrity_source"] == "audit_trail"
    assert result["stored_hash"] == result["computed_hash"]


def test_verify_integrity_uses_audit_trail_when_audit_log_is_missing():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    result = GovernanceService.verify_integrity(session, submission.sub_id)

    assert result["is_tampered"] is False
    assert result["integrity_source"] == "audit_trail"
    assert result["stored_hash"] == result["computed_hash"]


def test_verify_integrity_dispatches_to_stored_v1_schema_for_existing_audit_trail():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    audit_trail = session.query(AuditTrail).filter(AuditTrail.sub_id == submission.sub_id).one()
    v1_payload = build_committed_payload(
        session,
        submission.sub_id,
        schema_version=COMMIT_PAYLOAD_SCHEMA_VERSION_V1,
    )
    audit_trail.snapshot_json = canonical_json(v1_payload)
    audit_trail.payload_hash_sha256 = canonical_hash(v1_payload)
    session.commit()

    result = GovernanceService.verify_integrity(session, submission.sub_id)

    assert v1_payload["schema_version"] == COMMIT_PAYLOAD_SCHEMA_VERSION_V1
    assert result["is_tampered"] is False
    assert result["stored_hash"] == result["computed_hash"]


def test_stored_snapshot_integrity_hashes_audit_trail_snapshot_json():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    audit_trail = session.query(AuditTrail).filter(AuditTrail.sub_id == submission.sub_id).one()

    result = verify_stored_snapshot_integrity(audit_trail)

    assert result["verification_mode"] == "stored_snapshot"
    assert result["schema_version"] == COMMIT_PAYLOAD_SCHEMA_VERSION
    assert result["is_tampered"] is False
    assert result["stored_hash"] == result["computed_hash"]


def test_stored_snapshot_integrity_is_separate_from_live_state_integrity():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    audit_trail = session.query(AuditTrail).filter(AuditTrail.sub_id == submission.sub_id).one()
    tampered_payload = json.loads(audit_trail.snapshot_json)
    tampered_payload["submission"]["total_tco2eq"] = 99.0
    audit_trail.snapshot_json = canonical_json(tampered_payload)
    session.commit()

    stored_result = verify_stored_snapshot_integrity(audit_trail)
    live_result = GovernanceService.verify_integrity(session, submission.sub_id)

    assert stored_result["is_tampered"] is True
    assert stored_result["stored_hash"] != stored_result["computed_hash"]
    assert live_result["is_tampered"] is False
    assert live_result["stored_hash"] == live_result["computed_hash"]


def test_verify_integrity_detects_submission_total_tco2eq_tamper():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    submission.total_tco2eq = 99.0
    session.commit()

    result = GovernanceService.verify_integrity(session, submission.sub_id)

    assert result["is_tampered"] is True
    assert result["stored_hash"] != result["computed_hash"]


def test_verify_integrity_detects_activity_data_tamper():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    activity = session.query(ActivityData).filter(ActivityData.sub_id == submission.sub_id).one()
    activity.raw_input_data = 999.0
    session.commit()

    result = GovernanceService.verify_integrity(session, submission.sub_id)

    assert result["is_tampered"] is True
    assert result["stored_hash"] != result["computed_hash"]


def test_verify_integrity_detects_factor_snapshot_tamper():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    submission.factor_snapshot = {
        **submission.factor_snapshot,
        "electricity_kr": 0.9999,
    }
    session.commit()

    result = GovernanceService.verify_integrity(session, submission.sub_id)

    assert result["is_tampered"] is True
    assert result["stored_hash"] != result["computed_hash"]


def test_validation_log_status_does_not_override_review_event_projection():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    material_link = runtime_links_for_submission(session, submission)[0]
    validation_log = session.query(ValidationLog).filter_by(queue_item_id=material_link.queue_item_id).one()
    validation_log.status = "RFI_PENDING"
    session.commit()

    service = AnalysisDbReadService(session, bundle_id="pcf_runtime")
    queue_item = service.get_review_queue_item(material_link.analysis_run_id, material_link.queue_item_id)

    assert (
        ReviewQueueProjectionService.legacy_flat_from_validation_log(validation_log)["queue_status"]
        == "RFI_PENDING"
    )
    assert queue_item["review_status"] == "HUMAN_CONFIRMED"
    assert queue_item["resolution_status"] == "RESOLVED"


def test_legacy_review_queue_adapter_labels_validation_log_status_as_bridge_state():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    material_link = runtime_links_for_submission(session, submission)[0]
    validation_log = session.query(ValidationLog).filter_by(queue_item_id=material_link.queue_item_id).one()
    validation_log.status = "RFI_PENDING"
    session.commit()
    items = legacy_flat_review_items(session)

    item = next(row for row in items if row["queue_item_id"] == material_link.queue_item_id)
    assert item["bridge_status"] == "RFI_PENDING"
    assert item["bridge_status_source"] == "validation_log"
    assert item["review_status"] == "HUMAN_CONFIRMED"
    assert item["resolution_status"] == "RESOLVED"
    assert item["runtime_status_source"] == "analysis_review_event_projection"


def test_governance_review_queue_canonical_strips_bridge_fields_and_uses_runtime_status():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    material_link = runtime_links_for_submission(session, submission)[0]
    validation_log = session.query(ValidationLog).filter_by(queue_item_id=material_link.queue_item_id).one()
    validation_log.status = "RFI_PENDING"
    session.commit()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get("/api/governance/review-queue")

    assert response.status_code == 200
    payload = response.json()
    assert payload["meta"]["schema_version"] == "review_queue_read.v2"
    assert payload["meta"]["endpoint_lifecycle"] == "canonical"
    item = next(row for row in payload["items"] if row["runtime_ref"]["queue_item_id"] == material_link.queue_item_id)
    assert item["status"] == {
        "review_status": "HUMAN_CONFIRMED",
        "resolution_status": "RESOLVED",
        "source": "analysis_review_event_projection",
    }
    assert item["runtime_ref"]["analysis_run_id"] == material_link.analysis_run_id
    assert item["runtime_ref"]["queue_item_id"] == material_link.queue_item_id
    assert item["actions"]["comparison_url"] == (
        f"/api/analysis-runs/{material_link.analysis_run_id}"
        f"/review-queue/{material_link.queue_item_id}/comparison"
    )
    assert item["actions"]["can_open_comparison"] is True
    assert "rfi_template_draft" not in item["observation"]
    assert "review_item_id" not in item
    assert "queue_status" not in item
    assert "bridge_status" not in item
    assert "bridge_status_source" not in item
    assert "legacy_bridge" not in item


def test_governance_review_queue_disables_comparison_for_non_default_runtime_bundle():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    move_submission_runtime_bundle(session, submission, "synthetic_imported_bundle")
    link = runtime_links_for_submission(session, submission)[0]
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get("/api/governance/review-queue")

    assert response.status_code == 200
    payload = response.json()
    item = next(row for row in payload["items"] if row["runtime_ref"]["queue_item_id"] == link.queue_item_id)
    assert item["runtime_ref"]["synthetic_bundle_id"] == "synthetic_imported_bundle"
    assert item["actions"]["can_open_comparison"] is False
    assert item["actions"]["comparison_disabled_reason"] == "non_default_runtime_bundle"
    assert "comparison_url" not in item["actions"]


def test_governance_review_queue_canonical_does_not_create_authority_records():
    session = make_session()
    create_pcf_runtime_submission(session)
    before = {
        "review_events": session.query(AnalysisReviewEvent).count(),
        "applied_results": session.query(AnalysisAppliedResult).count(),
        "audit_trails": session.query(AuditTrail).count(),
    }
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get("/api/governance/review-queue")

    assert response.status_code == 200
    assert {
        "review_events": session.query(AnalysisReviewEvent).count(),
        "applied_results": session.query(AnalysisAppliedResult).count(),
        "audit_trails": session.query(AuditTrail).count(),
    } == before


def test_governance_review_queue_v2_endpoint_is_retired_after_canonical_promotion():
    session = make_session()
    create_pcf_runtime_submission(session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get("/api/governance/review-queue-v2")

    assert response.status_code == 404


def test_legacy_review_queue_adapter_keeps_closed_bridge_status_separate_from_runtime_review_status():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    material_link = runtime_links_for_submission(session, submission)[0]
    validation_log = session.query(ValidationLog).filter_by(queue_item_id=material_link.queue_item_id).one()
    validation_log.status = "CLOSED"
    session.commit()

    items = legacy_flat_review_items(session)

    item = next(row for row in items if row["queue_item_id"] == material_link.queue_item_id)
    assert item["queue_status"] == "CLOSED"
    assert item["bridge_status"] == "CLOSED"
    assert item["bridge_status_source"] == "validation_log"
    assert item["review_status"] == "HUMAN_CONFIRMED"
    assert item["resolution_status"] == "RESOLVED"
    assert item["runtime_status_source"] == "analysis_review_event_projection"


def test_legacy_review_queue_adapter_uses_review_runtime_context_boundary(monkeypatch):
    session = make_session()
    create_pcf_runtime_submission(session)
    validation_log_ids = [
        row.log_id
        for row in session.query(ValidationLog).order_by(ValidationLog.log_id).all()
    ]
    calls = []
    original_get_context = ReviewRuntimeContextService.get_legacy_review_item_context

    def tracking_get_context(db, review_item_id):
        calls.append(review_item_id)
        return original_get_context(db, review_item_id)

    monkeypatch.setattr(
        ReviewRuntimeContextService,
        "get_legacy_review_item_context",
        tracking_get_context,
    )
    legacy_flat_review_items(session)

    assert sorted(calls) == validation_log_ids


def test_reject_submission_records_rfi_review_events_for_linked_validation_logs():
    session = make_session()
    submission = create_pcf_runtime_submission(session)

    GovernanceService.reject_submission(
        session,
        submission.sub_id,
        "Need supplier evidence",
        reviewer_id="buyer-admin@local",
    )

    links = runtime_links_for_submission(session, submission)
    material_link, power_link = links

    events = session.query(AnalysisReviewEvent).all()
    assert len(events) == 2
    for event in events:
        assert_runtime_id(event.review_event_id, "REV")
    assert {event.synthetic_bundle_id for event in events} == {"pcf_runtime"}
    assert {event.analysis_run_id for event in events} == {material_link.analysis_run_id}
    assert {event.queue_item_id for event in events} == {link.queue_item_id for link in links}
    assert {event.reviewer_id for event in events} == {"buyer-admin@local"}
    assert {event.action for event in events} == {"REJECT_SUBMISSION"}
    assert {event.review_status for event in events} == {"NEEDS_EVIDENCE"}
    assert {event.resolution_status for event in events} == {"RFI_PENDING"}
    assert {event.review_reason for event in events} == {"Need supplier evidence"}
    assert session.query(AnalysisAppliedResult).count() == 0

    service = AnalysisDbReadService(session, bundle_id="pcf_runtime")
    queue_items = service.list_review_queue_items(material_link.analysis_run_id)
    assert {item["review_status"] for item in queue_items} == {"NEEDS_EVIDENCE"}
    assert {item["resolution_status"] for item in queue_items} == {"RFI_PENDING"}

    material_comparison = service.get_review_queue_comparison(material_link.analysis_run_id, material_link.queue_item_id)
    assert material_comparison["final_value"] == ""
    assert material_comparison["applied_policy"] == ""
    assert material_comparison["review_status"] == "NEEDS_EVIDENCE"
    assert material_comparison["resolution_status"] == "RFI_PENDING"
    assert material_comparison["difference_type"] == "UNRESOLVED"

    power_comparison = service.get_review_queue_comparison(power_link.analysis_run_id, power_link.queue_item_id)
    assert power_comparison["final_value"] == ""
    assert power_comparison["applied_policy"] == ""
    assert power_comparison["review_status"] == "NEEDS_EVIDENCE"
    assert power_comparison["resolution_status"] == "RFI_PENDING"
    assert power_comparison["difference_type"] == "UNRESOLVED"


def test_governance_review_queue_comparison_route_resolves_linked_validation_log():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    power_link = runtime_links_for_submission(session, submission)[1]
    validation_log = session.query(ValidationLog).filter_by(queue_item_id=power_link.queue_item_id).one()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get(f"/api/governance/review-queue/{validation_log.log_id}/comparison")

    assert response.status_code == 200
    comparison = response.json()
    assert comparison["review_item_id"] == validation_log.log_id
    assert comparison["sub_id"] == submission.sub_id
    assert comparison["analysis_run_id"] == power_link.analysis_run_id
    assert comparison["queue_item_id"] == power_link.queue_item_id
    assert comparison["initial_value"] == "12000.0"
    assert comparison["final_value"] == "12000.0"
    assert comparison["applied_policy"] == "ACCEPT_INITIAL"
    assert comparison["difference_type"] == "NO_VALUE_CHANGE"
    assert response.headers["x-endpoint-lifecycle"] == "legacy-compatibility"
    assert (
        response.headers["x-replaced-by"]
        == f"/api/analysis-runs/{power_link.analysis_run_id}/review-queue/{power_link.queue_item_id}/comparison"
    )


def test_legacy_comparison_route_does_not_advertise_unscoped_replacement_for_non_default_bundle():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    move_submission_runtime_bundle(session, submission, "synthetic_imported_bundle")
    power_link = runtime_links_for_submission(session, submission)[1]
    validation_log = session.query(ValidationLog).filter_by(queue_item_id=power_link.queue_item_id).one()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get(f"/api/governance/review-queue/{validation_log.log_id}/comparison")

    assert response.status_code == 200
    comparison = response.json()
    assert comparison["analysis_run_id"] == power_link.analysis_run_id
    assert comparison["queue_item_id"] == power_link.queue_item_id
    assert response.headers["x-endpoint-lifecycle"] == "legacy-compatibility"
    assert "x-replaced-by" not in response.headers
    assert response.headers["x-replacement-disabled-reason"] == "non_default_runtime_bundle"


def test_approve_submission_uses_analysis_resolution_command_for_linked_logs(monkeypatch):
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    calls = []

    def fake_resolve(self, analysis_run_id, queue_item_id, command):
        calls.append(
            {
                "bundle_id": self.bundle_id,
                "analysis_run_id": analysis_run_id,
                "queue_item_id": queue_item_id,
                "command": command.model_dump(),
            }
        )
        return {"review_event": {}, "applied_result": {}}

    monkeypatch.setattr(AnalysisReviewCommandService, "resolve_review_item", fake_resolve)

    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )

    links = runtime_links_for_submission(session, submission)
    assert [call["queue_item_id"] for call in calls] == [link.queue_item_id for link in links]
    assert {call["bundle_id"] for call in calls} == {"pcf_runtime"}
    assert {call["analysis_run_id"] for call in calls} == {links[0].analysis_run_id}
    assert {call["command"]["action"] for call in calls} == {"APPROVE_SUBMISSION"}
    assert {call["command"]["review_status"] for call in calls} == {"HUMAN_CONFIRMED"}
    assert {call["command"]["resolution_status"] for call in calls} == {"RESOLVED"}
    assert {call["command"]["applied_result"]["applied_policy"] for call in calls} == {"ACCEPT_INITIAL"}
    assert {call["command"]["applied_result"]["applied_by"] for call in calls} == {"buyer-admin@local"}


def test_reject_submission_uses_analysis_resolution_command_without_applied_result(monkeypatch):
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    calls = []

    def fake_resolve(self, analysis_run_id, queue_item_id, command):
        calls.append(
            {
                "bundle_id": self.bundle_id,
                "analysis_run_id": analysis_run_id,
                "queue_item_id": queue_item_id,
                "command": command.model_dump(),
            }
        )
        return {"review_event": {}, "applied_result": None}

    monkeypatch.setattr(AnalysisReviewCommandService, "resolve_review_item", fake_resolve)

    GovernanceService.reject_submission(
        session,
        submission.sub_id,
        "Need supplier evidence",
        reviewer_id="buyer-admin@local",
    )

    links = runtime_links_for_submission(session, submission)
    assert [call["queue_item_id"] for call in calls] == [link.queue_item_id for link in links]
    assert {call["bundle_id"] for call in calls} == {"pcf_runtime"}
    assert {call["command"]["action"] for call in calls} == {"REJECT_SUBMISSION"}
    assert {call["command"]["review_status"] for call in calls} == {"NEEDS_EVIDENCE"}
    assert {call["command"]["resolution_status"] for call in calls} == {"RFI_PENDING"}
    assert {call["command"]["review_reason"] for call in calls} == {"Need supplier evidence"}
    assert {call["command"]["applied_result"] for call in calls} == {None}


def test_approve_submission_rolls_back_when_linked_analysis_queue_item_is_missing():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    stale_link = runtime_links_for_submission(session, submission)[1]
    stale_link.queue_item_id = "RQ-MISSING"
    session.commit()

    with pytest.raises(KeyError, match="RQ-MISSING"):
        GovernanceService.approve_submission(
            session,
            submission.sub_id,
            reviewer_id="buyer-admin@local",
        )

    session.rollback()
    refreshed_submission = session.get(Submission, submission.sub_id)
    assert refreshed_submission.workflow_status == "SUBMITTED"
    assert session.query(AnalysisReviewEvent).count() == 0
    assert session.query(AnalysisAppliedResult).count() == 0


def create_pcf_runtime_submission(session):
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
    ReviewQueueService.create_review_logs(
        session,
        submission.sub_id,
        review_items=review_items,
    )
    session.commit()
    session.refresh(submission)
    return submission


def move_submission_runtime_bundle(session, submission, bundle_id):
    links = runtime_links_for_submission(session, submission)
    analysis_run_ids = {link.analysis_run_id for link in links}
    initial_result_ids = {link.initial_result_id for link in links}
    queue_item_ids = {link.queue_item_id for link in links}

    (
        session.query(AnalysisRun)
        .filter(AnalysisRun.analysis_run_id.in_(analysis_run_ids))
        .update({AnalysisRun.synthetic_bundle_id: bundle_id}, synchronize_session=False)
    )
    (
        session.query(InitialAnalysisResult)
        .filter(InitialAnalysisResult.initial_result_id.in_(initial_result_ids))
        .update({InitialAnalysisResult.synthetic_bundle_id: bundle_id}, synchronize_session=False)
    )
    (
        session.query(AnalysisReviewQueueItem)
        .filter(AnalysisReviewQueueItem.queue_item_id.in_(queue_item_ids))
        .update({AnalysisReviewQueueItem.synthetic_bundle_id: bundle_id}, synchronize_session=False)
    )
    (
        session.query(SubmissionAnalysisQueueLink)
        .filter(SubmissionAnalysisQueueLink.sub_id == submission.sub_id)
        .update({SubmissionAnalysisQueueLink.synthetic_bundle_id: bundle_id}, synchronize_session=False)
    )
    (
        session.query(ValidationLog)
        .filter(ValidationLog.sub_id == submission.sub_id)
        .update({ValidationLog.synthetic_bundle_id: bundle_id}, synchronize_session=False)
    )
    session.commit()


def runtime_links_for_submission(session, submission):
    return (
        session.query(SubmissionAnalysisQueueLink)
        .filter(SubmissionAnalysisQueueLink.sub_id == submission.sub_id)
        .order_by(SubmissionAnalysisQueueLink.link_id)
        .all()
    )


def legacy_flat_review_items(session):
    logs = session.query(ValidationLog).order_by(ValidationLog.created_at.desc()).all()
    return [
        ReviewQueueProjectionService.legacy_flat_from_validation_log(log, db=session)
        for log in logs
    ]


def applied_results_for_links(session, links):
    results = []
    for link in links:
        results.extend(
            session.query(AnalysisAppliedResult)
            .filter(
                AnalysisAppliedResult.synthetic_bundle_id == link.synthetic_bundle_id,
                AnalysisAppliedResult.analysis_run_id == link.analysis_run_id,
                AnalysisAppliedResult.queue_item_id == link.queue_item_id,
            )
            .order_by(AnalysisAppliedResult.applied_at, AnalysisAppliedResult.applied_id)
            .all()
        )
    return results


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def assert_runtime_id(value: str, prefix: str) -> None:
    assert re.fullmatch(rf"{prefix}-[0-9a-f]{{16}}", value)


def fake_buyer_user():
    class Company:
        tier_level = 0

    class User:
        email = "buyer-admin@local"
        company = Company()

    return User()
