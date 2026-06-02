from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User, ValidationLog
from security.authz import Action, require_action
from services.analysis_db_service import AnalysisDbReadService
from services.governance_service import GovernanceService
from services.review_queue_service import ReviewQueueService

router = APIRouter(prefix="/api/governance", tags=["Governance"])


class RejectSubmissionRequest(BaseModel):
    reason: str


@router.post("/approve/{submission_id}")
def approve_submission(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_SUBMISSION_APPROVE)),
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
    current_user: User = Depends(require_action(Action.GOVERNANCE_SUBMISSION_REJECT)),
):
    result = GovernanceService.reject_submission(db, submission_id, request.reason, reviewer_id=current_user.email)
    return {
        "status": "success",
        "sub_id": result.sub_id,
        "workflow_status": result.workflow_status,
        "rfi_reason": result.rfi_reason,
    }


@router.get("/verify/{submission_id}")
def verify_integrity(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_INTEGRITY_VERIFY)),
):
    return GovernanceService.verify_integrity(db, submission_id)


@router.get("/review-queue")
def get_review_queue(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_REVIEW_QUEUE_READ)),
):
    return {"items": ReviewQueueService.list_review_items(db)}


@router.get("/review-queue/{review_item_id}/comparison")
def get_review_queue_comparison(
    review_item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_REVIEW_COMPARISON_READ)),
):
    validation_log = db.query(ValidationLog).filter(ValidationLog.log_id == review_item_id).first()
    if validation_log is None:
        raise HTTPException(status_code=404, detail="Review item not found")
    is_linked_to_analysis = (
        validation_log.synthetic_bundle_id
        and validation_log.analysis_run_id
        and validation_log.queue_item_id
    )
    if not is_linked_to_analysis:
        raise HTTPException(status_code=404, detail="Review item is not linked to analysis runtime")

    try:
        comparison = (
            AnalysisDbReadService(db, bundle_id=validation_log.synthetic_bundle_id)
            .get_review_queue_comparison(
                validation_log.analysis_run_id,
                validation_log.queue_item_id,
            )
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {
        "review_item_id": validation_log.log_id,
        "sub_id": validation_log.sub_id,
        **comparison,
    }
