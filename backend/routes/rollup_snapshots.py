from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from routes.auth import TierChecker
from services.rollup_snapshot_command_service import (
    RollupSnapshotCommandService,
    RollupSnapshotCreationError,
)

router = APIRouter(prefix="/api/rollup-snapshots", tags=["Rollup Snapshots"])


class RollupSnapshotCreate(BaseModel):
    product_id: int
    reporting_period: str
    created_at: str | None = None


@router.post("", status_code=status.HTTP_201_CREATED)
def create_rollup_snapshot(
    request: RollupSnapshotCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        snapshot = RollupSnapshotCommandService.create_for_product(
            db,
            request.product_id,
            reporting_period=request.reporting_period,
            created_by=current_user.email,
            created_at=request.created_at or datetime.utcnow().replace(microsecond=0).isoformat(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RollupSnapshotCreationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"status": "success", "data": snapshot}
