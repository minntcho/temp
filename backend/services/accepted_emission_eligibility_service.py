from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from database.models import AnalysisAppliedResult, Submission, ValidationLog
from services.analysis_db_service import AnalysisDbReadService


@dataclass(frozen=True)
class ReviewTraceSummary:
    linked_queue_item_count: int
    reviewed_queue_item_count: int
    resolved_queue_item_count: int
    applied_result_count: int


class AcceptedEmissionEligibilityService:
    @staticmethod
    def evaluate_submission(db: Session, submission_id: int) -> dict[str, int | bool | str]:
        submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
        if submission is None:
            raise KeyError(f"submission not found: {submission_id}")

        linked_logs = AcceptedEmissionEligibilityService._linked_validation_logs(db, submission_id)
        trace = AcceptedEmissionEligibilityService._review_trace_summary(db, linked_logs)
        result = {
            "submission_id": submission.sub_id,
            "eligible": False,
            "target_authority": "AcceptedEmission",
            "source_authority": "AnalysisReviewEvent+AnalysisAppliedResult",
            "candidate_value_source": "legacy_submission_total_tco2eq",
            "reviewed_queue_item_count": trace.reviewed_queue_item_count,
            "applied_result_count": trace.applied_result_count,
        }

        if trace.linked_queue_item_count == 0 or trace.reviewed_queue_item_count == 0:
            return {**result, "reason": "missing_analysis_review_trace"}

        if submission.workflow_status != "ACCEPTED":
            return {**result, "reason": "submission_not_accepted"}

        if trace.resolved_queue_item_count != trace.reviewed_queue_item_count:
            return {**result, "reason": "unresolved_analysis_review_items"}

        if trace.applied_result_count != trace.reviewed_queue_item_count:
            return {**result, "reason": "missing_applied_results"}

        return {**result, "eligible": True, "reason": "eligible_for_accepted_emission"}

    @staticmethod
    def _linked_validation_logs(db: Session, submission_id: int) -> list[ValidationLog]:
        return (
            db.query(ValidationLog)
            .filter(
                ValidationLog.sub_id == submission_id,
                ValidationLog.synthetic_bundle_id.isnot(None),
                ValidationLog.analysis_run_id.isnot(None),
                ValidationLog.queue_item_id.isnot(None),
            )
            .order_by(ValidationLog.log_id)
            .all()
        )

    @staticmethod
    def _review_trace_summary(db: Session, linked_logs: list[ValidationLog]) -> ReviewTraceSummary:
        queue_item_keys = [
            (log.synthetic_bundle_id, log.analysis_run_id, log.queue_item_id)
            for log in linked_logs
            if log.synthetic_bundle_id and log.analysis_run_id and log.queue_item_id
        ]
        unique_queue_item_keys = list(dict.fromkeys(queue_item_keys))
        reviewed_queue_item_count = 0
        resolved_queue_item_count = 0
        applied_result_count = 0

        for bundle_id, analysis_run_id, queue_item_id in unique_queue_item_keys:
            try:
                queue_item = AnalysisDbReadService(db, bundle_id=bundle_id).get_review_queue_item(
                    analysis_run_id,
                    queue_item_id,
                )
            except KeyError:
                continue

            reviewed_queue_item_count += 1
            if queue_item["resolution_status"] == "RESOLVED":
                resolved_queue_item_count += 1
            if AcceptedEmissionEligibilityService._has_applied_result(
                db,
                bundle_id=bundle_id,
                analysis_run_id=analysis_run_id,
                queue_item_id=queue_item_id,
            ):
                applied_result_count += 1

        return ReviewTraceSummary(
            linked_queue_item_count=len(unique_queue_item_keys),
            reviewed_queue_item_count=reviewed_queue_item_count,
            resolved_queue_item_count=resolved_queue_item_count,
            applied_result_count=applied_result_count,
        )

    @staticmethod
    def _has_applied_result(
        db: Session,
        *,
        bundle_id: str,
        analysis_run_id: str,
        queue_item_id: str,
    ) -> bool:
        return (
            db.query(AnalysisAppliedResult)
            .filter(
                AnalysisAppliedResult.synthetic_bundle_id == bundle_id,
                AnalysisAppliedResult.analysis_run_id == analysis_run_id,
                AnalysisAppliedResult.queue_item_id == queue_item_id,
            )
            .first()
            is not None
        )
