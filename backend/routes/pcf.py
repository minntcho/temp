from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import schemas
from database.connection import get_db
from database.models import Product, Submission, User
from security.authz import Action, require_action
from security.company_visibility import scope_company_owned_query_v1
from services.pcf_submission_command_service import (
    PcfSubmissionCommandService,
    PcfSubmissionConflict,
    PcfSubmissionPolicyError,
)
from services.rollup_service import RollupService

router = APIRouter(prefix="/api/pcf", tags=["PCF Calculation"])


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
    submissions = scope_company_owned_query_v1(
        db.query(Submission),
        current_user,
        Submission.company_id,
    ).all()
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
    product = scope_company_owned_query_v1(
        db.query(Product).filter(Product.product_id == product_id),
        current_user,
        Product.company_id,
    ).first()
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return RollupService.calculate_accepted_emission_rollup(db, product_id)
