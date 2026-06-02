from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from security.authz import Action, require_action
from services.accepted_emission_command_service import (
    AcceptedEmissionCommandService,
    AcceptedEmissionPromotionError,
)
from services.accepted_emission_eligibility_service import AcceptedEmissionEligibilityService

router = APIRouter(prefix="/api/accepted-emissions", tags=["Accepted Emissions"])


class AcceptedEmissionPromotionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    accepted_at: str | None = None


@router.get("/submissions/{submission_id}/eligibility")
def get_accepted_emission_eligibility(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ACCEPTED_EMISSION_ELIGIBILITY_READ)),
):
    try:
        result = AcceptedEmissionEligibilityService.evaluate_submission(db, submission_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {"status": "success", "data": result}


@router.post("/from-submission/{submission_id}", status_code=status.HTTP_201_CREATED)
def promote_submission_to_accepted_emission(
    submission_id: int,
    request: AcceptedEmissionPromotionRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ACCEPTED_EMISSION_PROMOTE)),
):
    try:
        accepted_at = request.accepted_at if request and request.accepted_at else utc_timestamp()
        result = AcceptedEmissionCommandService.create_for_submission(
            db,
            submission_id,
            accepted_by=current_user.email,
            accepted_at=accepted_at,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AcceptedEmissionPromotionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"status": "success", "data": result}


def utc_timestamp() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat()
