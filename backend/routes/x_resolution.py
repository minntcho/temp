from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from security.authz import Action, require_action
from services.x_resolution_service import XResolutionPacketSnapshotRequired, XResolutionService

router = APIRouter(prefix="/api/x-resolution", tags=["X Resolution"])


class AiAssistRequestCreate(BaseModel):
    purpose: str


class AiAssistResultCreate(BaseModel):
    recommended_action: str
    candidate_ranking: list[dict[str, Any]]
    evidence_backed_findings: list[dict[str, Any]]
    inferences: list[str]
    missing_information: list[str]
    rfi_draft: str | None = None
    warnings: list[str]


@router.get("/tasks")
def list_x_resolution_tasks(
    x_type: str | None = None,
    review_status: str | None = None,
    bundle_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.X_RESOLUTION_TASK_LIST)),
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
    current_user: User = Depends(require_action(Action.X_RESOLUTION_TASK_PACKET_READ)),
):
    try:
        return XResolutionService.get_task_packet(
            db,
            task_id=task_id,
            bundle_id=bundle_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except XResolutionPacketSnapshotRequired as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/tasks/{task_id}/ai-assist-requests", status_code=201)
def create_ai_assist_request(
    task_id: str,
    request: AiAssistRequestCreate,
    bundle_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.X_RESOLUTION_AI_ASSIST_REQUEST)),
):
    try:
        return XResolutionService.create_ai_assist_request(
            db,
            task_id=task_id,
            bundle_id=bundle_id,
            purpose=request.purpose,
            requested_by=current_user.email,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except XResolutionPacketSnapshotRequired as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/ai-assist-requests/{request_id}/result", status_code=201)
def create_ai_assist_result(
    request_id: str,
    result: AiAssistResultCreate,
    bundle_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.X_RESOLUTION_AI_ASSIST_RESULT)),
):
    try:
        return XResolutionService.create_ai_assist_result(
            db,
            request_id=request_id,
            bundle_id=bundle_id,
            result=result.model_dump(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
