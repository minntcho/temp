from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from security.authz import Action, require_action
from services.decision_attempt_service import DecisionAttemptService
from services.decision_evidence_service import DecisionEvidenceService
from services.decision_receipt_service import DecisionReceiptService
from services.rollup_receipt_policy_hash_service import RollupReceiptPolicyHashService
from services.rollup_snapshot_command_service import (
    InvalidRollupSnapshotTransition,
    RollupSnapshotCommandService,
    RollupSnapshotCreationError,
)

router = APIRouter(prefix="/api/rollup-snapshots", tags=["Rollup Snapshots"])


class RollupSnapshotCreate(BaseModel):
    product_id: int
    reporting_period: str
    created_at: str | None = None


class RollupSnapshotStatusChange(BaseModel):
    changed_at: str | None = None


class RollupSnapshotApprovalRevocation(BaseModel):
    changed_at: str | None = None
    reason: str

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reason is required")
        return value.strip()


class RollupSnapshotRetraction(BaseModel):
    changed_at: str | None = None
    reason: str

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reason is required")
        return value.strip()


class RollupSnapshotSupersede(BaseModel):
    changed_at: str | None = None
    replacement_snapshot_id: str
    reason: str

    @field_validator("replacement_snapshot_id")
    @classmethod
    def replacement_snapshot_id_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("replacement_snapshot_id is required")
        return value.strip()

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reason is required")
        return value.strip()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_rollup_snapshot(
    request: RollupSnapshotCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_CREATE)),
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


@router.post("/{snapshot_id}/revoke-approval")
def revoke_rollup_snapshot_approval(
    snapshot_id: str,
    request: RollupSnapshotApprovalRevocation,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_REVOKE_APPROVAL)),
):
    try:
        snapshot = RollupSnapshotCommandService.revoke_approval(
            db,
            snapshot_id,
            changed_by=current_user.email,
            changed_at=request.changed_at or datetime.utcnow().replace(microsecond=0).isoformat(),
            reason=request.reason,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidRollupSnapshotTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"status": "success", "data": snapshot}


@router.post("/{snapshot_id}/ready-for-review")
def mark_rollup_snapshot_ready_for_review(
    snapshot_id: str,
    request: RollupSnapshotStatusChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_READY_FOR_REVIEW)),
):
    try:
        snapshot = RollupSnapshotCommandService.mark_ready_for_review(
            db,
            snapshot_id,
            changed_by=current_user.email,
            changed_at=request.changed_at or datetime.utcnow().replace(microsecond=0).isoformat(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidRollupSnapshotTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"status": "success", "data": snapshot}


@router.post("/{snapshot_id}/approve")
def approve_rollup_snapshot(
    snapshot_id: str,
    request: RollupSnapshotStatusChange,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_APPROVE)),
):
    try:
        snapshot = RollupSnapshotCommandService.mark_approved(
            db,
            snapshot_id,
            changed_by=current_user.email,
            changed_by_company_id=current_user.company_id,
            changed_at=request.changed_at or datetime.utcnow().replace(microsecond=0).isoformat(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidRollupSnapshotTransition as exc:
        _record_rollup_command_guard_attempt(
            db,
            snapshot_id,
            current_user,
            http_request,
            action=Action.ROLLUP_SNAPSHOT_APPROVE,
            deny_reason=_rollup_command_guard_reason(Action.ROLLUP_SNAPSHOT_APPROVE, str(exc)),
        )
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"status": "success", "data": snapshot}


@router.post("/{snapshot_id}/publish")
def publish_rollup_snapshot(
    snapshot_id: str,
    request: RollupSnapshotStatusChange,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_PUBLISH)),
):
    try:
        snapshot = RollupSnapshotCommandService.mark_published(
            db,
            snapshot_id,
            changed_by=current_user.email,
            changed_by_company_id=current_user.company_id,
            changed_at=request.changed_at or datetime.utcnow().replace(microsecond=0).isoformat(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidRollupSnapshotTransition as exc:
        _record_rollup_command_guard_attempt(
            db,
            snapshot_id,
            current_user,
            http_request,
            action=Action.ROLLUP_SNAPSHOT_PUBLISH,
            deny_reason=_rollup_command_guard_reason(Action.ROLLUP_SNAPSHOT_PUBLISH, str(exc)),
        )
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"status": "success", "data": snapshot}


def _record_rollup_command_guard_attempt(
    db: Session,
    snapshot_id: str,
    current_user: User,
    request: Request,
    *,
    action: Action,
    deny_reason: str,
) -> None:
    try:
        DecisionAttemptService.record_command_guard_denied_attempt(
            db,
            action=action.value,
            subject_type="RollupSnapshot",
            subject_id=snapshot_id,
            actor=current_user,
            deny_reason=deny_reason,
            request_path=request.url.path,
            request_method=request.method,
        )
        db.commit()
    except Exception:
        db.rollback()


def _rollup_command_guard_reason(action: Action, message: str) -> str:
    if (
        action == Action.ROLLUP_SNAPSHOT_PUBLISH
        and message.startswith("accepted emissions are no longer publishable")
    ):
        return "source_emission_not_publishable"
    if action == Action.ROLLUP_SNAPSHOT_SUPERSEDE and "must be PUBLISHED" in message:
        return "replacement_snapshot_not_publishable"
    if "cannot transition from" in message:
        return "invalid_status_transition"
    return "command_guard_rejected"


@router.get("/{snapshot_id}/decision-receipt")
def get_rollup_snapshot_decision_receipt(
    snapshot_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_DECISION_RECEIPT_READ)),
):
    try:
        receipt = DecisionReceiptService.get_rollup_publish_receipt(db, snapshot_id=snapshot_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {"status": "success", "data": receipt}


@router.get("/{snapshot_id}/decision-receipts")
def list_rollup_snapshot_decision_receipts(
    snapshot_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_DECISION_RECEIPT_READ)),
):
    try:
        receipts = DecisionReceiptService.list_rollup_snapshot_receipts(db, snapshot_id=snapshot_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {"status": "success", "data": receipts}


@router.get("/{snapshot_id}/decision-receipts/{receipt_id}/policy-verification")
def verify_rollup_snapshot_decision_receipt_policy_hashes(
    snapshot_id: str,
    receipt_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_DECISION_RECEIPT_READ)),
):
    try:
        verification = RollupReceiptPolicyHashService.verify_receipt_policy_hashes(
            db,
            snapshot_id=snapshot_id,
            receipt_id=receipt_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {"status": "success", "data": verification}


@router.get("/{snapshot_id}/decision-attempts")
def list_rollup_snapshot_decision_attempts(
    snapshot_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_DECISION_ATTEMPT_READ)),
):
    try:
        attempts = DecisionAttemptService.list_rollup_snapshot_attempts(db, snapshot_id=snapshot_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {"status": "success", "data": attempts}


@router.get("/{snapshot_id}/decision-evidence")
def list_rollup_snapshot_decision_evidence(
    snapshot_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_DECISION_EVIDENCE_READ)),
):
    try:
        evidence = DecisionEvidenceService.list_rollup_snapshot_evidence(db, snapshot_id=snapshot_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {"status": "success", "data": evidence}


@router.post("/{snapshot_id}/retract")
def retract_rollup_snapshot(
    snapshot_id: str,
    request: RollupSnapshotRetraction,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_RETRACT)),
):
    try:
        snapshot = RollupSnapshotCommandService.retract_published(
            db,
            snapshot_id,
            changed_by=current_user.email,
            changed_by_company_id=current_user.company_id,
            changed_at=request.changed_at or datetime.utcnow().replace(microsecond=0).isoformat(),
            reason=request.reason,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidRollupSnapshotTransition as exc:
        _record_rollup_command_guard_attempt(
            db,
            snapshot_id,
            current_user,
            http_request,
            action=Action.ROLLUP_SNAPSHOT_RETRACT,
            deny_reason=_rollup_command_guard_reason(Action.ROLLUP_SNAPSHOT_RETRACT, str(exc)),
        )
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"status": "success", "data": snapshot}


@router.post("/{snapshot_id}/supersede")
def supersede_rollup_snapshot(
    snapshot_id: str,
    request: RollupSnapshotSupersede,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.ROLLUP_SNAPSHOT_SUPERSEDE)),
):
    try:
        snapshot = RollupSnapshotCommandService.supersede_published(
            db,
            snapshot_id,
            replacement_snapshot_id=request.replacement_snapshot_id,
            changed_by=current_user.email,
            changed_by_company_id=current_user.company_id,
            changed_at=request.changed_at or datetime.utcnow().replace(microsecond=0).isoformat(),
            reason=request.reason,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidRollupSnapshotTransition as exc:
        _record_rollup_command_guard_attempt(
            db,
            snapshot_id,
            current_user,
            http_request,
            action=Action.ROLLUP_SNAPSHOT_SUPERSEDE,
            deny_reason=_rollup_command_guard_reason(Action.ROLLUP_SNAPSHOT_SUPERSEDE, str(exc)),
        )
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"status": "success", "data": snapshot}
