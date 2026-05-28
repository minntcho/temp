import json
import hashlib
from sqlalchemy.orm import Session
from fastapi import HTTPException
from database.models import Submission, AuditLog
from datetime import datetime

class GovernanceService:
    @staticmethod
    def _generate_hash(data: dict) -> str:
        """데이터 무결성을 위한 SHA-256 해시 생성"""
        # 딕셔너리를 정렬된 JSON 문자열로 변환하여 일관성 유지
        json_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(json_str.encode('utf-8')).hexdigest()

    @staticmethod
    def approve_submission(db: Session, submission_id: int):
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
        
        db.commit()
        db.refresh(submission)
        return submission

    @staticmethod
    def reject_submission(db: Session, submission_id: int, reason: str):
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
