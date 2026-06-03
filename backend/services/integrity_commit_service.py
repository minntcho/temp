from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from database.models import (
    ActivityData,
    AnalysisAppliedResult,
    AnalysisReviewEvent,
    AuditTrail,
    Submission,
)
from services.review_runtime_context_service import ReviewRuntimeContextService, ReviewRuntimeLink


COMMIT_PAYLOAD_SCHEMA_VERSION_V1 = "pcf_committed_payload.v1"
COMMIT_PAYLOAD_SCHEMA_VERSION_V2 = "pcf_committed_payload.v2"
COMMIT_PAYLOAD_SCHEMA_VERSION = COMMIT_PAYLOAD_SCHEMA_VERSION_V2
LIVE_STATE_INTEGRITY_MODE = "live_state"
STORED_SNAPSHOT_INTEGRITY_MODE = "stored_snapshot"


def build_committed_payload(
    db: Session,
    submission_id: int,
    *,
    schema_version: str = COMMIT_PAYLOAD_SCHEMA_VERSION,
) -> dict[str, Any]:
    submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
    if submission is None:
        raise KeyError(f"submission not found: {submission_id}")

    activities = (
        db.query(ActivityData)
        .filter(ActivityData.sub_id == submission_id)
        .order_by(ActivityData.act_id)
        .all()
    )
    review_links = ReviewRuntimeContextService.list_links_for_submission(db, submission_id)
    legacy_review_item_ids = ReviewRuntimeContextService.list_legacy_review_item_ids_for_submission(
        db,
        submission_id,
    )
    if schema_version == COMMIT_PAYLOAD_SCHEMA_VERSION_V1:
        review_trace = _build_review_trace_v1(db, review_links, legacy_review_item_ids)
    elif schema_version == COMMIT_PAYLOAD_SCHEMA_VERSION_V2:
        review_trace = _build_review_trace_v2(db, review_links, legacy_review_item_ids)
    else:
        raise ValueError(f"unsupported committed payload schema version: {schema_version}")

    return {
        "schema_version": schema_version,
        "submission": {
            "sub_id": submission.sub_id,
            "company_id": submission.company_id,
            "product_id": submission.product_id,
            "reporting_month": submission.reporting_month,
            "submission_type": submission.submission_type,
            "workflow_status": submission.workflow_status,
            "total_tco2eq": submission.total_tco2eq,
        },
        "activity_data": [
            {
                "act_id": activity.act_id,
                "raw_input": activity.raw_input,
                "normalized_material": activity.normalized_material,
                "raw_input_data": activity.raw_input_data,
                "total_power": activity.total_power,
                "total_lng": activity.total_lng,
                "allocated_ratio": activity.allocated_ratio,
            }
            for activity in activities
        ],
        "applied_factors": submission.factor_snapshot or {},
        "review_trace": review_trace,
    }


def canonical_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def verify_stored_snapshot_integrity(audit_trail: AuditTrail) -> dict[str, Any]:
    payload = load_audit_trail_snapshot_payload(audit_trail)
    computed_hash = canonical_hash(payload)

    return {
        "verification_mode": STORED_SNAPSHOT_INTEGRITY_MODE,
        "schema_version": payload_schema_version(payload),
        "is_tampered": computed_hash != audit_trail.payload_hash_sha256,
        "stored_hash": audit_trail.payload_hash_sha256,
        "computed_hash": computed_hash,
    }


def verify_live_state_integrity(
    db: Session,
    audit_trail: AuditTrail,
    submission_id: int,
) -> dict[str, Any]:
    stored_payload = load_audit_trail_snapshot_payload(audit_trail)
    schema_version = payload_schema_version(stored_payload)
    payload = build_committed_payload(db, submission_id, schema_version=schema_version)
    computed_hash = canonical_hash(payload)

    return {
        "verification_mode": LIVE_STATE_INTEGRITY_MODE,
        "schema_version": payload_schema_version(payload),
        "is_tampered": computed_hash != audit_trail.payload_hash_sha256,
        "stored_hash": audit_trail.payload_hash_sha256,
        "computed_hash": computed_hash,
    }


def load_audit_trail_snapshot_payload(audit_trail: AuditTrail) -> dict[str, Any]:
    payload = json.loads(audit_trail.snapshot_json)
    if not isinstance(payload, dict):
        raise ValueError("AuditTrail.snapshot_json must contain a JSON object")
    return payload


def payload_schema_version(payload: dict[str, Any]) -> str:
    schema_version = payload.get("schema_version")
    if isinstance(schema_version, str) and schema_version:
        return schema_version
    return "unknown"


def _build_review_trace_v1(
    db: Session,
    review_links: list[ReviewRuntimeLink],
    legacy_review_item_ids: list[int],
) -> dict[str, list[int] | list[str]]:
    applied_result_ids: list[str] = []
    for link in review_links:
        applied_results = (
            db.query(AnalysisAppliedResult)
            .filter(
                AnalysisAppliedResult.synthetic_bundle_id == link.synthetic_bundle_id,
                AnalysisAppliedResult.analysis_run_id == link.analysis_run_id,
                AnalysisAppliedResult.queue_item_id == link.queue_item_id,
            )
            .order_by(AnalysisAppliedResult.applied_at, AnalysisAppliedResult.applied_id)
            .all()
        )
        applied_result_ids.extend(result.applied_id for result in applied_results)

    return {
        "validation_log_ids": legacy_review_item_ids,
        "analysis_run_ids": _unique([link.analysis_run_id for link in review_links]),
        "queue_item_ids": _unique([link.queue_item_id for link in review_links]),
        "applied_result_ids": _unique(applied_result_ids),
    }


def _build_review_trace_v2(
    db: Session,
    review_links: list[ReviewRuntimeLink],
    legacy_review_item_ids: list[int],
) -> dict[str, dict[str, Any]]:
    applied_result_rows: list[AnalysisAppliedResult] = []
    for link in review_links:
        applied_result_rows.extend(_applied_results_for_link(db, link))

    review_event_keys = [
        (result.synthetic_bundle_id, result.review_event_id)
        for result in applied_result_rows
        if result.review_event_id
    ]
    if len(review_event_keys) != len(applied_result_rows):
        missing_ids = [
            result.applied_id
            for result in applied_result_rows
            if not result.review_event_id
        ]
        raise ValueError(
            "pcf_committed_payload.v2 requires AnalysisAppliedResult.review_event_id; "
            f"missing for {missing_ids}"
        )

    review_events = _review_events_by_key(db, _unique_pairs(review_event_keys))
    return {
        "canonical": {
            "runtime_links": [
                {
                    "synthetic_bundle_id": link.synthetic_bundle_id,
                    "analysis_run_id": link.analysis_run_id,
                    "queue_item_id": link.queue_item_id,
                    "initial_result_id": link.initial_result_id,
                }
                for link in review_links
            ],
            "applied_results": [
                {
                    "synthetic_bundle_id": result.synthetic_bundle_id,
                    "applied_id": result.applied_id,
                    "review_event_id": result.review_event_id,
                    "analysis_run_id": result.analysis_run_id,
                    "queue_item_id": result.queue_item_id,
                    "initial_result_id": result.initial_result_id,
                    "applied_value": result.applied_value or "",
                    "applied_unit": result.applied_unit or "",
                    "applied_policy": result.applied_policy,
                }
                for result in applied_result_rows
            ],
        },
        "record": {
            "review_events": [
                _review_event_record(review_events[key])
                for key in _unique_pairs(review_event_keys)
            ],
        },
        "legacy_bridge": {
            "validation_log_ids": legacy_review_item_ids,
            "deprecated": True,
        },
    }


def _applied_results_for_link(
    db: Session,
    link: ReviewRuntimeLink,
) -> list[AnalysisAppliedResult]:
    return (
        db.query(AnalysisAppliedResult)
        .filter(
            AnalysisAppliedResult.synthetic_bundle_id == link.synthetic_bundle_id,
            AnalysisAppliedResult.analysis_run_id == link.analysis_run_id,
            AnalysisAppliedResult.queue_item_id == link.queue_item_id,
        )
        .order_by(AnalysisAppliedResult.applied_at, AnalysisAppliedResult.applied_id)
        .all()
    )


def _review_events_by_key(
    db: Session,
    keys: list[tuple[str, str]],
) -> dict[tuple[str, str], AnalysisReviewEvent]:
    events: dict[tuple[str, str], AnalysisReviewEvent] = {}
    for bundle_id, review_event_id in keys:
        event = db.get(
            AnalysisReviewEvent,
            {
                "synthetic_bundle_id": bundle_id,
                "review_event_id": review_event_id,
            },
        )
        if event is None:
            raise ValueError(f"review event not found for applied result trace: {review_event_id}")
        events[(bundle_id, review_event_id)] = event
    return events


def _review_event_record(event: AnalysisReviewEvent) -> dict[str, str]:
    return {
        "synthetic_bundle_id": event.synthetic_bundle_id,
        "review_event_id": event.review_event_id,
        "analysis_run_id": event.analysis_run_id,
        "queue_item_id": event.queue_item_id,
        "action": event.action,
        "review_status": event.review_status,
        "resolution_status": event.resolution_status,
    }


def _unique(values: list[str]) -> list[str]:
    seen = set()
    result = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _unique_pairs(values: list[tuple[str, str]]) -> list[tuple[str, str]]:
    seen = set()
    result = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result
