from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from database.models import (
    ActivityData,
    AnalysisAppliedResult,
    Submission,
    ValidationLog,
)


COMMIT_PAYLOAD_SCHEMA_VERSION = "pcf_committed_payload.v1"


def build_committed_payload(db: Session, submission_id: int) -> dict[str, Any]:
    submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
    if submission is None:
        raise KeyError(f"submission not found: {submission_id}")

    activities = (
        db.query(ActivityData)
        .filter(ActivityData.sub_id == submission_id)
        .order_by(ActivityData.act_id)
        .all()
    )
    validation_logs = (
        db.query(ValidationLog)
        .filter(ValidationLog.sub_id == submission_id)
        .order_by(ValidationLog.log_id)
        .all()
    )

    return {
        "schema_version": COMMIT_PAYLOAD_SCHEMA_VERSION,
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
        "review_trace": _build_review_trace(db, validation_logs),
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


def _build_review_trace(db: Session, validation_logs: list[ValidationLog]) -> dict[str, list[int] | list[str]]:
    applied_result_ids: list[str] = []
    for log in validation_logs:
        if not log.synthetic_bundle_id or not log.analysis_run_id or not log.queue_item_id:
            continue
        applied_results = (
            db.query(AnalysisAppliedResult)
            .filter(
                AnalysisAppliedResult.synthetic_bundle_id == log.synthetic_bundle_id,
                AnalysisAppliedResult.analysis_run_id == log.analysis_run_id,
                AnalysisAppliedResult.queue_item_id == log.queue_item_id,
            )
            .order_by(AnalysisAppliedResult.applied_id)
            .all()
        )
        applied_result_ids.extend(result.applied_id for result in applied_results)

    return {
        "validation_log_ids": [log.log_id for log in validation_logs],
        "analysis_run_ids": _unique([log.analysis_run_id for log in validation_logs if log.analysis_run_id]),
        "queue_item_ids": _unique([log.queue_item_id for log in validation_logs if log.queue_item_id]),
        "applied_result_ids": _unique(applied_result_ids),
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
