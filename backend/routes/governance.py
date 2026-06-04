from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from security.authz import Action, require_action
from services.analysis_db_service import AnalysisDbReadService
from services.governance_service import GovernanceService
from services.review_queue_read_view_service import ReviewQueueReadViewService
from services.review_queue_service import ReviewQueueService
from services.review_runtime_context_service import ReviewRuntimeContextService

router = APIRouter(prefix="/api/governance", tags=["Governance"])
LEGACY_REVIEW_QUEUE_REPLACED_BY = "/api/governance/review-queue-v2"


def _mark_legacy_review_queue_route(response: Response, *, replaced_by: str) -> None:
    response.headers["X-Endpoint-Lifecycle"] = "legacy-compatibility"
    response.headers["X-Replaced-By"] = replaced_by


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
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_REVIEW_QUEUE_READ)),
):
    _mark_legacy_review_queue_route(response, replaced_by=LEGACY_REVIEW_QUEUE_REPLACED_BY)
    return {"items": ReviewQueueService.list_review_items(db)}


@router.get("/review-queue-v2")
def get_review_queue_v2(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_REVIEW_QUEUE_READ)),
):
    return ReviewQueueReadViewService.list_items(db)


@router.get("/review-queue/{review_item_id}/comparison")
def get_review_queue_comparison(
    review_item_id: int,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_REVIEW_COMPARISON_READ)),
):
    context = ReviewRuntimeContextService.get_legacy_review_item_context(db, review_item_id)
    if context is None:
        raise HTTPException(status_code=404, detail="Review item not found")
    if context.link is None:
        raise HTTPException(status_code=404, detail="Review item is not linked to analysis runtime")

    try:
        comparison = (
            AnalysisDbReadService(db, bundle_id=context.link.synthetic_bundle_id)
            .get_review_queue_comparison(
                context.link.analysis_run_id,
                context.link.queue_item_id,
            )
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    _mark_legacy_review_queue_route(
        response,
        replaced_by=(
            f"/api/analysis-runs/{context.link.analysis_run_id}"
            f"/review-queue/{context.link.queue_item_id}/comparison"
        ),
    )

    return {
        "review_item_id": context.review_item_id,
        "sub_id": context.sub_id,
        **comparison,
    }
