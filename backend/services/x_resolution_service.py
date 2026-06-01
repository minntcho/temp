from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from database.models import ValidationLog, XResolutionTask
from services.review_queue_service import ReviewQueueService


class XResolutionService:
    MATERIAL_FIELD_PATH = "activity_data.raw_input"

    @classmethod
    def create_material_tasks_for_validation_logs(
        cls,
        db: Session,
        validation_logs: list[ValidationLog],
    ) -> list[XResolutionTask]:
        tasks: list[XResolutionTask] = []
        next_sequences: dict[str, int] = {}

        for log in validation_logs:
            review_item = ReviewQueueService.from_validation_log(log)
            failure_reason = cls.material_failure_reason(review_item)
            if (
                failure_reason is None
                or not log.synthetic_bundle_id
                or not log.analysis_run_id
                or not log.queue_item_id
            ):
                continue
            if cls._existing_task(db, log) is not None:
                continue

            bundle_id = str(log.synthetic_bundle_id)
            if bundle_id not in next_sequences:
                next_sequences[bundle_id] = cls._next_task_sequence(db, bundle_id)

            task = XResolutionTask(
                synthetic_bundle_id=bundle_id,
                task_id=f"XRT-{next_sequences[bundle_id]:04d}",
                x_type="material",
                raw_value=string_or_none(review_item.get("raw_value")),
                target_governance_id_type="material_id",
                program_status=cls.program_status_for(failure_reason),
                failure_reason=failure_reason,
                candidate_count=len(review_item.get("candidate_json") or []),
                ai_recommendation=cls.ai_recommendation_for(failure_reason),
                ai_request_status="not_requested",
                review_status="pending",
                apply_status="not_applied",
                impact_level=cls.impact_level_for(review_item),
                analysis_run_id=str(log.analysis_run_id),
                queue_item_id=str(log.queue_item_id),
                validation_log_id=log.log_id,
                created_at=timestamp_from_log(log),
            )
            db.add(task)
            tasks.append(task)
            next_sequences[bundle_id] += 1

        return tasks

    @classmethod
    def material_failure_reason(cls, review_item: dict[str, Any]) -> str | None:
        if review_item.get("field_path") != cls.MATERIAL_FIELD_PATH:
            return None
        decision = str(review_item.get("decision", ""))
        if decision == "mapped_candidate":
            return None
        if decision == "evidence_required":
            return "evidence_required"
        if decision == "new_catalog_candidate":
            return "new_governance_candidate"
        candidates = review_item.get("candidate_json") or []
        if len(candidates) > 1:
            return "ambiguous_candidates"
        if len(candidates) == 1:
            return "low_confidence"
        return "no_candidate"

    @staticmethod
    def program_status_for(failure_reason: str) -> str:
        if failure_reason == "ambiguous_candidates":
            return "ambiguous"
        return "failed"

    @staticmethod
    def ai_recommendation_for(failure_reason: str) -> str:
        if failure_reason in {
            "evidence_required",
            "new_governance_candidate",
            "ambiguous_candidates",
            "no_candidate",
        }:
            return "recommended"
        return "not_needed"

    @staticmethod
    def impact_level_for(review_item: dict[str, Any]) -> str:
        if str(review_item.get("decision", "")) in {"new_catalog_candidate", "evidence_required"}:
            return "medium"
        return "low"

    @staticmethod
    def _existing_task(db: Session, log: ValidationLog) -> XResolutionTask | None:
        return (
            db.query(XResolutionTask)
            .filter(
                XResolutionTask.synthetic_bundle_id == log.synthetic_bundle_id,
                XResolutionTask.analysis_run_id == log.analysis_run_id,
                XResolutionTask.queue_item_id == log.queue_item_id,
            )
            .first()
        )

    @staticmethod
    def _next_task_sequence(db: Session, bundle_id: str) -> int:
        max_sequence = 0
        for row in db.query(XResolutionTask).filter(XResolutionTask.synthetic_bundle_id == bundle_id).all():
            value = str(row.task_id)
            if not value.startswith("XRT-"):
                continue
            sequence_text = value.removeprefix("XRT-")
            if sequence_text.isdigit():
                max_sequence = max(max_sequence, int(sequence_text))
        return max_sequence + 1


def timestamp_from_log(log: ValidationLog) -> str:
    if log.created_at is not None:
        return log.created_at.replace(microsecond=0).isoformat()
    return datetime.utcnow().replace(microsecond=0).isoformat()


def string_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None
