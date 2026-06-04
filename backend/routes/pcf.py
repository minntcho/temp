from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import schemas
from database.connection import get_db
from database.models import Product, Submission, User
from security.authz import Action, require_action
from services.pcf_submission_command_service import (
    PcfSubmissionCommandService,
    PcfSubmissionConflict,
    PcfSubmissionPolicyError,
)
from services.rollup_service import RollupService

router = APIRouter(prefix="/api/pcf", tags=["PCF Calculation"])


def _can_view_all_pcf_data(current_user: User) -> bool:
    company = getattr(current_user, "company", None)
    return getattr(company, "tier_level", None) == 0


@router.post("/calculate")
def calculate_pcf(
    request: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.PCF_SUBMISSION_SUBMIT)),
):
    try:
        result = PcfSubmissionCommandService.submit(
            db,
            payload=request,
            current_user=current_user,
        )
    except (PcfSubmissionConflict, PcfSubmissionPolicyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"status": "success", "data": result}


@router.get("/status/{month}")
def get_monthly_status(
    month: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.PCF_STATUS_READ)),
):
    submission = (
        db.query(Submission)
        .filter(
            Submission.company_id == current_user.company_id,
            Submission.reporting_month == month,
        )
        .first()
    )

    if not submission:
        return {"status": "NOT_STARTED"}

    return {
        "status": submission.workflow_status,
        "sub_id": submission.sub_id,
        "rfi_reason": submission.rfi_reason,
    }


@router.get("/dashboard", response_model=List[schemas.SubmissionResponse])
def get_pcf_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.PCF_DASHBOARD_READ)),
):
    submissions_query = db.query(Submission)
    if not _can_view_all_pcf_data(current_user):
        submissions_query = submissions_query.filter(
            Submission.company_id == current_user.company_id
        )
    submissions = submissions_query.all()
    return [
        schemas.SubmissionResponse.from_orm_with_masking(
            submission,
            current_user.company.tier_level,
        )
        for submission in submissions
    ]


@router.get("/rollup/{product_id}")
def get_product_rollup(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.PCF_ROLLUP_READ)),
):
    if not _can_view_all_pcf_data(current_user):
        product = (
            db.query(Product)
            .filter(
                Product.product_id == product_id,
                Product.company_id == current_user.company_id,
            )
            .first()
        )
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found")
    return RollupService.calculate_accepted_emission_rollup(db, product_id)
