from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from routes.auth import TierChecker
from services.x_resolution_service import XResolutionService

router = APIRouter(prefix="/api/x-resolution", tags=["X Resolution"])


@router.get("/tasks")
def list_x_resolution_tasks(
    x_type: str | None = None,
    review_status: str | None = None,
    bundle_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    return {
        "items": XResolutionService.list_tasks(
            db,
            x_type=x_type,
            review_status=review_status,
            bundle_id=bundle_id,
        )
    }


@router.get("/tasks/{task_id}/packet")
def get_x_resolution_packet(
    task_id: str,
    bundle_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        return XResolutionService.get_task_packet(
            db,
            task_id=task_id,
            bundle_id=bundle_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
