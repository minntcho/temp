import json
import hashlib
from sqlalchemy.orm import Session
from fastapi import HTTPException
from database.models import (
    AnalysisAppliedResult,
    AnalysisReviewEvent,
    AnalysisReviewQueueItem,
    AuditLog,
    InitialAnalysisResult,
    Submission,
    ValidationLog,
)
from datetime import datetime

class GovernanceService:
    @staticmethod
    def _generate_hash(data: dict) -> str:
        """데이터 무결성을 위한 SHA-256 해시 생성"""
        # 딕셔너리를 정렬된 JSON 문자열로 변환하여 일관성 유지
        json_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(json_str.encode('utf-8')).hexdigest()

    @staticmethod
    def approve_submission(db: Session, submission_id: int, reviewer_id: str = "system"):
        """승인 처리: 스냅샷 생성 및 해시 저장 (WORM Compliance)"""
        submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
        if not submission:
            raise HTTPException(status_code=404, detail="Submission not found")
        
        if submission.workflow_status == "ACCEPTED":
            raise HTTPException(status_code=400, detail="Already accepted")

        # 1. 배출계수 스냅샷 생성 (예시 데이터 구조화)
        current_factor = {
            "electricity_kr": 0.4500,
            "unit": "tCO2eq/MWh",
            "source": "IEA 2024",
            "timestamp": datetime.now().isoformat()
        }
        
        # 2. 메인 테이블에 스냅샷 저장
        submission.factor_snapshot = current_factor
        submission.workflow_status = "ACCEPTED"
        
        # 3. 해시값 추출 및 Audit Log 저장
        snapshot_hash = GovernanceService._generate_hash(current_factor)
        
        existing_log = db.query(AuditLog).filter(AuditLog.sub_id == submission_id).first()
        if existing_log:
            existing_log.snapshot_hash = snapshot_hash
        else:
            new_log = AuditLog(sub_id=submission_id, snapshot_hash=snapshot_hash)
            db.add(new_log)

        GovernanceService._record_analysis_review_events(
            db,
            submission_id=submission_id,
            reviewer_id=reviewer_id,
            action="APPROVE_SUBMISSION",
            review_status="HUMAN_CONFIRMED",
            resolution_status="RESOLVED",
            review_reason="submission_approved",
            comment="",
        )
        GovernanceService._record_analysis_applied_results(
            db,
            submission_id=submission_id,
            applied_by=reviewer_id,
            applied_policy="ACCEPT_INITIAL",
        )
        
        db.commit()
        db.refresh(submission)
        return submission

    @staticmethod
    def reject_submission(db: Session, submission_id: int, reason: str, reviewer_id: str = "system"):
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
        GovernanceService._record_analysis_review_events(
            db,
            submission_id=submission_id,
            reviewer_id=reviewer_id,
            action="REJECT_SUBMISSION",
            review_status="NEEDS_EVIDENCE",
            resolution_status="RFI_PENDING",
            review_reason=clean_reason,
            comment=clean_reason,
        )

        db.commit()
        db.refresh(submission)
        return submission

    @staticmethod
    def verify_integrity(db: Session, submission_id: int):
        """실시간 데이터 무결성 검증 (Audit Log 대조)"""
        submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
        audit_log = db.query(AuditLog).filter(AuditLog.sub_id == submission_id).first()
        
        if not submission or not audit_log:
            raise HTTPException(status_code=404, detail="Submission or Audit Log missing")

        if not submission.factor_snapshot:
            return {"is_tampered": True, "detail": "No snapshot data to verify"}

        # 현재 DB의 스냅샷 데이터를 다시 해싱
        current_hash = GovernanceService._generate_hash(submission.factor_snapshot)
        
        # 저장된 해시값과 대조
        is_tampered = current_hash != audit_log.snapshot_hash
        
        return {
            "sub_id": submission_id,
            "is_tampered": is_tampered,
            "stored_hash": audit_log.snapshot_hash,
            "computed_hash": current_hash,
            "status": submission.workflow_status
        }

    @staticmethod
    def _record_analysis_review_events(
        db: Session,
        *,
        submission_id: int,
        reviewer_id: str,
        action: str,
        review_status: str,
        resolution_status: str,
        review_reason: str,
        comment: str,
    ) -> None:
        logs = (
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
        created_at = datetime.utcnow().replace(microsecond=0).isoformat()
        for log in logs:
            db.add(
                AnalysisReviewEvent(
                    synthetic_bundle_id=log.synthetic_bundle_id,
                    review_event_id=GovernanceService._next_review_event_id(db, log.synthetic_bundle_id),
                    analysis_run_id=log.analysis_run_id,
                    queue_item_id=log.queue_item_id,
                    reviewer_id=reviewer_id,
                    action=action,
                    review_status=review_status,
                    resolution_status=resolution_status,
                    review_reason=review_reason,
                    comment=comment,
                    created_at=created_at,
                )
            )
            db.flush()

    @staticmethod
    def _record_analysis_applied_results(
        db: Session,
        *,
        submission_id: int,
        applied_by: str,
        applied_policy: str,
    ) -> None:
        logs = (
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
        applied_at = datetime.utcnow().replace(microsecond=0).isoformat()
        for log in logs:
            queue_item = GovernanceService._get_analysis_queue_item(db, log)
            if queue_item is None:
                continue
            initial_result = GovernanceService._get_initial_analysis_result(db, log.synthetic_bundle_id, queue_item)
            if initial_result is None:
                continue

            db.add(
                AnalysisAppliedResult(
                    synthetic_bundle_id=log.synthetic_bundle_id,
                    applied_id=GovernanceService._next_applied_result_id(db, log.synthetic_bundle_id),
                    analysis_run_id=log.analysis_run_id,
                    queue_item_id=log.queue_item_id,
                    initial_result_id=queue_item.initial_result_id,
                    applied_value=GovernanceService._applied_value(initial_result),
                    applied_unit=GovernanceService._applied_unit(initial_result.metric),
                    applied_policy=applied_policy,
                    applied_by=applied_by,
                    applied_at=applied_at,
                )
            )
            db.flush()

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

    @staticmethod
    def _next_review_event_id(db: Session, bundle_id: str) -> str:
        max_sequence = 0
        for row in db.query(AnalysisReviewEvent).filter(AnalysisReviewEvent.synthetic_bundle_id == bundle_id).all():
            value = str(row.review_event_id)
            if not value.startswith("REV-"):
                continue
            sequence_text = value.removeprefix("REV-")
            if sequence_text.isdigit():
                max_sequence = max(max_sequence, int(sequence_text))
        return f"REV-{max_sequence + 1:04d}"

    @staticmethod
    def _next_applied_result_id(db: Session, bundle_id: str) -> str:
        max_sequence = 0
        for row in db.query(AnalysisAppliedResult).filter(AnalysisAppliedResult.synthetic_bundle_id == bundle_id).all():
            value = str(row.applied_id)
            if not value.startswith("APP-"):
                continue
            sequence_text = value.removeprefix("APP-")
            if sequence_text.isdigit():
                max_sequence = max(max_sequence, int(sequence_text))
        return f"APP-{max_sequence + 1:04d}"
