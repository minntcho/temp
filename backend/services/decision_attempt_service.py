from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from database.models import DecisionAttempt, User
from services.runtime_id_generation import generate_unique_runtime_id


class DecisionAttemptService:
    @staticmethod
    def record_authz_denied_attempt(
        db: Session,
        *,
        action: str,
        subject_type: str,
        subject_id: str,
        actor: User,
        request_path: str,
        request_method: str,
        created_at: str | None = None,
    ) -> DecisionAttempt:
        return DecisionAttemptService.record_denied_attempt(
            db,
            action=action,
            subject_type=subject_type,
            subject_id=subject_id,
            actor=actor,
            deny_stage="AUTHZ",
            deny_reason="missing_required_action",
            request_path=request_path,
            request_method=request_method,
            created_at=created_at,
        )

    @staticmethod
    def record_command_guard_denied_attempt(
        db: Session,
        *,
        action: str,
        subject_type: str,
        subject_id: str,
        actor: User,
        deny_reason: str,
        request_path: str,
        request_method: str,
        created_at: str | None = None,
    ) -> DecisionAttempt:
        return DecisionAttemptService.record_denied_attempt(
            db,
            action=action,
            subject_type=subject_type,
            subject_id=subject_id,
            actor=actor,
            deny_stage="COMMAND_GUARD",
            deny_reason=deny_reason,
            request_path=request_path,
            request_method=request_method,
            created_at=created_at,
        )

    @staticmethod
    def record_denied_attempt(
        db: Session,
        *,
        action: str,
        subject_type: str,
        subject_id: str,
        actor: User,
        deny_stage: str,
        deny_reason: str,
        request_path: str,
        request_method: str,
        created_at: str | None = None,
    ) -> DecisionAttempt:
        attempt = DecisionAttempt(
            decision_attempt_id=generate_unique_runtime_id(
                db,
                DecisionAttempt,
                "decision_attempt_id",
                "DA",
            ),
            action=action,
            subject_type=subject_type,
            subject_id=subject_id,
            actor_user_id=actor.email,
            actor_company_id=actor.company_id,
            outcome="DENY",
            deny_stage=deny_stage,
            deny_reason=deny_reason,
            request_path=request_path,
            request_method=request_method,
            created_at=created_at or datetime.utcnow().replace(microsecond=0).isoformat(),
        )
        db.add(attempt)
        return attempt
