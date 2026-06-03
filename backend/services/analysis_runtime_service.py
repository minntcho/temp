from __future__ import annotations

import os
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from database.models import (
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
    SubmissionAnalysisQueueLink,
)
from services.review_queue_service import ReviewQueueService

ANALYSIS_RUNTIME_BUNDLE_ID_ENV = "ANALYSIS_RUNTIME_BUNDLE_ID"
ANALYSIS_DB_BUNDLE_ID_ENV = "ANALYSIS_DB_BUNDLE_ID"
DEFAULT_ANALYSIS_RUNTIME_BUNDLE_ID = "pcf_runtime"


class AnalysisRuntimeService:
    @classmethod
    def create_for_pcf_submission(
        cls,
        db: Session,
        *,
        submission: Any,
        activity: Any,
        payload: dict[str, Any],
        bundle_id: str | None = None,
        review_items: list[dict[str, Any]] | None = None,
    ) -> AnalysisRun:
        resolved_bundle_id = bundle_id or cls.bundle_id_from_environment()
        if review_items is None:
            review_items = ReviewQueueService.build_mock_review_items(payload)
        created_at = utc_timestamp()

        analysis_run_id = f"AR-{next_scoped_sequence(db, resolved_bundle_id, AnalysisRun, 'analysis_run_id', 'AR'):04d}"
        analysis_run = AnalysisRun(
            synthetic_bundle_id=resolved_bundle_id,
            analysis_run_id=analysis_run_id,
            artifact_run_id=f"pcf-submission-{submission.sub_id}",
            profile_name="pcf_submission",
            input_source="pcf_calculate",
            started_at=created_at,
            finished_at=created_at,
            status="COMPLETED",
        )
        db.add(analysis_run)

        next_initial_sequence = next_scoped_sequence(
            db,
            resolved_bundle_id,
            InitialAnalysisResult,
            "initial_result_id",
            "IAR",
        )
        next_queue_sequence = next_scoped_sequence(
            db,
            resolved_bundle_id,
            AnalysisReviewQueueItem,
            "queue_item_id",
            "RQ",
        )

        for review_item in review_items:
            initial_result_id = f"IAR-{next_initial_sequence:04d}"
            queue_item_id = f"RQ-{next_queue_sequence:04d}"
            next_initial_sequence += 1
            next_queue_sequence += 1

            target_id = target_id_for(activity.act_id, review_item)
            auto_status = auto_status_for(review_item)
            review_item["synthetic_bundle_id"] = resolved_bundle_id
            review_item["analysis_run_id"] = analysis_run_id
            review_item["initial_result_id"] = initial_result_id
            review_item["queue_item_id"] = queue_item_id
            db.add(
                InitialAnalysisResult(
                    synthetic_bundle_id=resolved_bundle_id,
                    initial_result_id=initial_result_id,
                    analysis_run_id=analysis_run_id,
                    target_type="activity_data",
                    target_id=target_id,
                    raw_value=string_or_none(review_item.get("raw_value")),
                    normalized_value=string_or_none(review_item.get("normalized_value")),
                    metric=str(review_item.get("field_path", "")),
                    auto_status=auto_status,
                    score=float_or_none(review_item.get("confidence")),
                    severity=severity_for(auto_status),
                    reason_code=str(review_item.get("decision", "review_required")),
                    proxy_used=False,
                    proxy_value=None,
                    proxy_reason=None,
                    created_at=created_at,
                )
            )
            db.add(
                AnalysisReviewQueueItem(
                    synthetic_bundle_id=resolved_bundle_id,
                    queue_item_id=queue_item_id,
                    analysis_run_id=analysis_run_id,
                    initial_result_id=initial_result_id,
                    target_type="activity_data",
                    target_id=target_id,
                    item_type=item_type_for(review_item),
                    auto_status=auto_status,
                    review_status="UNREVIEWED",
                    resolution_status="OPEN",
                    assigned_to=None,
                    created_at=created_at,
                )
            )
            db.add(
                SubmissionAnalysisQueueLink(
                    sub_id=submission.sub_id,
                    act_id=activity.act_id,
                    synthetic_bundle_id=resolved_bundle_id,
                    analysis_run_id=analysis_run_id,
                    initial_result_id=initial_result_id,
                    queue_item_id=queue_item_id,
                    field_path=str(review_item.get("field_path", "unknown")),
                    source="pcf_runtime",
                    created_at=created_at,
                )
            )

        return analysis_run

    @staticmethod
    def bundle_id_from_environment() -> str:
        return (
            os.getenv(ANALYSIS_RUNTIME_BUNDLE_ID_ENV)
            or os.getenv(ANALYSIS_DB_BUNDLE_ID_ENV)
            or DEFAULT_ANALYSIS_RUNTIME_BUNDLE_ID
        )


def next_scoped_sequence(
    db: Session,
    bundle_id: str,
    entity: type,
    id_attribute: str,
    prefix: str,
) -> int:
    max_sequence = 0
    id_prefix = f"{prefix}-"
    for row in db.query(entity).filter(entity.synthetic_bundle_id == bundle_id).all():
        value = str(getattr(row, id_attribute))
        if not value.startswith(id_prefix):
            continue
        sequence_text = value.removeprefix(id_prefix)
        if sequence_text.isdigit():
            max_sequence = max(max_sequence, int(sequence_text))
    return max_sequence + 1


def target_id_for(activity_id: int, review_item: dict[str, Any]) -> str:
    return f"ACT-{activity_id}:{review_item.get('field_path', 'unknown')}"


def auto_status_for(review_item: dict[str, Any]) -> str:
    decision = str(review_item.get("decision", ""))
    if decision in {"evidence_required", "invalid_number"}:
        return "AUTO_BLOCKED"
    if decision == "numeric_outlier":
        return "AUTO_SUSPECTED"
    return "AUTO_WATCH"


def item_type_for(review_item: dict[str, Any]) -> str:
    field_path = str(review_item.get("field_path", ""))
    decision = str(review_item.get("decision", ""))
    if field_path == "activity_data.raw_input":
        return "MATERIAL_REVIEW"
    if decision == "numeric_outlier":
        return "ANOMALY_REVIEW"
    return "FIELD_REVIEW"


def severity_for(auto_status: str) -> str:
    if auto_status in {"AUTO_BLOCKED", "AUTO_SUSPECTED"}:
        return "HIGH"
    if auto_status == "AUTO_WATCH":
        return "MEDIUM"
    return "LOW"


def string_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None


def float_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def utc_timestamp() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat()
