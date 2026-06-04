from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Submission, User
from security.authz import Action, require_action
from security.company_visibility import scope_company_owned_query_v1
from services.analysis_db_service import AnalysisDbReadService
from services.governance_service import GovernanceService
from services.review_queue_read_view_service import ReviewQueueReadViewService
from services.review_runtime_context_service import ReviewRuntimeContextService

router = APIRouter(prefix="/api/governance", tags=["Governance"])


def _mark_legacy_review_queue_route(
    response: Response,
    *,
    replaced_by: str | None = None,
    replacement_disabled_reason: str | None = None,
) -> None:
    response.headers["X-Endpoint-Lifecycle"] = "legacy-compatibility"
    if replaced_by:
        response.headers["X-Replaced-By"] = replaced_by
    if replacement_disabled_reason:
        response.headers["X-Replacement-Disabled-Reason"] = replacement_disabled_reason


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
    # Object-scope guard: verify is reachable by any assigned principal, so a
    # tier-1/2 supplier must not learn another company's submission integrity by id.
    # Reuse the company-visibility scope so a non-owner sees a 404 indistinguishable
    # from a missing record.
    visible_submission = scope_company_owned_query_v1(
        db.query(Submission).filter(Submission.sub_id == submission_id),
        current_user,
        Submission.company_id,
    ).first()
    if visible_submission is None:
        raise HTTPException(status_code=404, detail="Submission or Audit Trail missing")
    return GovernanceService.verify_integrity(db, submission_id)


@router.get("/review-queue")
def get_review_queue(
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

    comparison_action = ReviewQueueReadViewService.comparison_action(
        synthetic_bundle_id=context.link.synthetic_bundle_id,
        analysis_run_id=context.link.analysis_run_id,
        queue_item_id=context.link.queue_item_id,
    )
    _mark_legacy_review_queue_route(
        response,
        replaced_by=comparison_action.get("comparison_url"),
        replacement_disabled_reason=comparison_action.get("comparison_disabled_reason"),
    )

    return {
        "review_item_id": context.review_item_id,
        "sub_id": context.sub_id,
        **comparison,
    }
