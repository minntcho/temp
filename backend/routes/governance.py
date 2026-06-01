from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from routes.auth import TierChecker
from services.governance_service import GovernanceService
from services.review_queue_service import ReviewQueueService

router = APIRouter(prefix="/api/governance", tags=["Governance"])


class RejectSubmissionRequest(BaseModel):
    reason: str


@router.post("/approve/{submission_id}")
def approve_submission(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    result = GovernanceService.approve_submission(db, submission_id, reviewer_id=current_user.email)
    return {
        "status": "success",
        "sub_id": result.sub_id,
        "workflow_status": result.workflow_status,
    }


@router.post("/reject/{submission_id}")
def reject_submission(
    submission_id: int,
    request: RejectSubmissionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    result = GovernanceService.reject_submission(db, submission_id, request.reason, reviewer_id=current_user.email)
    return {
        "status": "success",
        "sub_id": result.sub_id,
        "workflow_status": result.workflow_status,
        "rfi_reason": result.rfi_reason,
    }


@router.get("/verify/{submission_id}")
def verify_integrity(submission_id: int, db: Session = Depends(get_db)):
    return GovernanceService.verify_integrity(db, submission_id)


@router.get("/review-queue")
def get_review_queue(
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    return {"items": ReviewQueueService.list_review_items(db)}
