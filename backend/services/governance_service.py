import hashlib
import json
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from database.models import (
    AnalysisReviewQueueItem,
    AuditLog,
    InitialAnalysisResult,
    Submission,
    ValidationLog,
)
from services.analysis_review_command_service import (
    AnalysisReviewCommandService,
    AppliedResultCommand,
    ResolveReviewItemCommand,
)


class GovernanceService:
    @staticmethod
    def _generate_hash(data: dict) -> str:
        json_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(json_str.encode("utf-8")).hexdigest()

    @staticmethod
    def approve_submission(db: Session, submission_id: int, reviewer_id: str = "system"):
        try:
            submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
            if not submission:
                raise HTTPException(status_code=404, detail="Submission not found")

            if submission.workflow_status == "ACCEPTED":
                raise HTTPException(status_code=400, detail="Already accepted")

            current_factor = {
                "electricity_kr": 0.4500,
                "unit": "tCO2eq/MWh",
                "source": "IEA 2024",
                "timestamp": datetime.now().isoformat(),
            }

            submission.factor_snapshot = current_factor
            submission.workflow_status = "ACCEPTED"

            snapshot_hash = GovernanceService._generate_hash(current_factor)
            existing_log = db.query(AuditLog).filter(AuditLog.sub_id == submission_id).first()
            if existing_log:
                existing_log.snapshot_hash = snapshot_hash
            else:
                db.add(AuditLog(sub_id=submission_id, snapshot_hash=snapshot_hash))

            GovernanceService._resolve_analysis_review_items(
                db,
                submission_id=submission_id,
                reviewer_id=reviewer_id,
                action="APPROVE_SUBMISSION",
                review_status="HUMAN_CONFIRMED",
                resolution_status="RESOLVED",
                review_reason="submission_approved",
                comment="",
                applied_by=reviewer_id,
                applied_policy="ACCEPT_INITIAL",
            )

            db.commit()
            db.refresh(submission)
            return submission
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def reject_submission(db: Session, submission_id: int, reason: str, reviewer_id: str = "system"):
        try:
            submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
            if not submission:
                raise HTTPException(status_code=404, detail="Submission not found")

            if submission.workflow_status == "ACCEPTED":
                raise HTTPException(status_code=400, detail="Accepted submission cannot be rejected")

            clean_reason = reason.strip()
            if not clean_reason:
                raise HTTPException(status_code=400, detail="Rejection reason is required")

            submission.workflow_status = "RFI_REQUESTED"
            submission.rfi_reason = clean_reason
            GovernanceService._resolve_analysis_review_items(
                db,
                submission_id=submission_id,
                reviewer_id=reviewer_id,
                action="REJECT_SUBMISSION",
                review_status="NEEDS_EVIDENCE",
                resolution_status="RFI_PENDING",
                review_reason=clean_reason,
                comment=clean_reason,
                applied_by=None,
                applied_policy=None,
            )

            db.commit()
            db.refresh(submission)
            return submission
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def verify_integrity(db: Session, submission_id: int):
        submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
        audit_log = db.query(AuditLog).filter(AuditLog.sub_id == submission_id).first()

        if not submission or not audit_log:
            raise HTTPException(status_code=404, detail="Submission or Audit Log missing")

        if not submission.factor_snapshot:
            return {"is_tampered": True, "detail": "No snapshot data to verify"}

        current_hash = GovernanceService._generate_hash(submission.factor_snapshot)
        is_tampered = current_hash != audit_log.snapshot_hash

        return {
            "sub_id": submission_id,
            "is_tampered": is_tampered,
            "stored_hash": audit_log.snapshot_hash,
            "computed_hash": current_hash,
            "status": submission.workflow_status,
        }

    @staticmethod
    def _resolve_analysis_review_items(
        db: Session,
        *,
        submission_id: int,
        reviewer_id: str,
        action: str,
        review_status: str,
        resolution_status: str,
        review_reason: str,
        comment: str,
        applied_by: str | None,
        applied_policy: str | None,
    ) -> None:
        created_at = datetime.utcnow().replace(microsecond=0).isoformat()
        for log in GovernanceService._linked_validation_logs(db, submission_id):
            queue_item = GovernanceService._get_analysis_queue_item(db, log)
            if queue_item is None:
                raise KeyError(f"review queue item not found: {log.queue_item_id}")

            applied_result = None
            if applied_by is not None and applied_policy is not None:
                initial_result = GovernanceService._get_initial_analysis_result(db, log.synthetic_bundle_id, queue_item)
                if initial_result is None:
                    raise KeyError(f"initial analysis result not found: {queue_item.initial_result_id}")
                applied_result = AppliedResultCommand(
                    applied_value=GovernanceService._applied_value(initial_result),
                    applied_unit=GovernanceService._applied_unit(initial_result.metric),
                    applied_policy=applied_policy,
                    applied_by=applied_by,
                    applied_at=created_at,
                )

            AnalysisReviewCommandService(
                db,
                bundle_id=log.synthetic_bundle_id,
                autocommit=False,
            ).resolve_review_item(
                log.analysis_run_id,
                log.queue_item_id,
                ResolveReviewItemCommand(
                    reviewer_id=reviewer_id,
                    action=action,
                    review_status=review_status,
                    resolution_status=resolution_status,
                    review_reason=review_reason,
                    comment=comment,
                    created_at=created_at,
                    applied_result=applied_result,
                ),
            )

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
    def _get_analysis_queue_item(db: Session, log: ValidationLog) -> AnalysisReviewQueueItem | None:
        return (
            db.query(AnalysisReviewQueueItem)
            .filter(
                AnalysisReviewQueueItem.synthetic_bundle_id == log.synthetic_bundle_id,
                AnalysisReviewQueueItem.analysis_run_id == log.analysis_run_id,
                AnalysisReviewQueueItem.queue_item_id == log.queue_item_id,
            )
            .first()
        )

    @staticmethod
    def _get_initial_analysis_result(
        db: Session,
        bundle_id: str,
        queue_item: AnalysisReviewQueueItem,
    ) -> InitialAnalysisResult | None:
        return (
            db.query(InitialAnalysisResult)
            .filter(
                InitialAnalysisResult.synthetic_bundle_id == bundle_id,
                InitialAnalysisResult.analysis_run_id == queue_item.analysis_run_id,
                InitialAnalysisResult.initial_result_id == queue_item.initial_result_id,
            )
            .first()
        )

    @staticmethod
    def _applied_value(initial_result: InitialAnalysisResult) -> str:
        if initial_result.normalized_value not in {None, ""}:
            return str(initial_result.normalized_value)
        if initial_result.raw_value not in {None, ""}:
            return str(initial_result.raw_value)
        return ""

    @staticmethod
    def _applied_unit(metric: str) -> str:
        units_by_metric = {
            "activity_data.total_power": "MWh",
            "activity_data.raw_input": "",
        }
        return units_by_metric.get(metric, "")
