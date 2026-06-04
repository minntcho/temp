"""Action-based authorization seam.

Routes depend on an :class:`Action`, never on a tier number. ``require_action``
resolves the current principal and decides allow/deny. In v1 the decision is a
behavior-preserving snapshot of the per-route tier gates that existed before this
seam (see ``docs/architecture/authority-contracts.md`` §1). The phase-2 policy
catalog plugs in at ``_allowed_for`` without touching any route.
"""

from __future__ import annotations

from enum import Enum

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from routes.auth import get_current_user
from security.principal import is_assigned_principal_tier
from services.decision_attempt_service import DecisionAttemptService


class Action(str, Enum):
    """Canonical action identity = the dotted lowercase value.

    ``class Action(str, Enum)`` (not ``enum.StrEnum``, which is 3.11+) so members
    are real ``str`` instances and serialize to the dotted string on the wire.
    Emit ``.value`` explicitly when crossing the wire / catalog: on Python 3.9
    ``str(Action.X)`` returns ``"Action.X"``, not the value.
    """

    # pcf
    PCF_SUBMISSION_SUBMIT = "pcf_submission.submit"
    PCF_STATUS_READ = "pcf.status.read"
    PCF_DASHBOARD_READ = "pcf.dashboard.read"
    PCF_ROLLUP_READ = "pcf.rollup.read"
    # accepted emission
    ACCEPTED_EMISSION_ELIGIBILITY_READ = "accepted_emission.eligibility.read"
    ACCEPTED_EMISSION_PROMOTE = "accepted_emission.promote"
    # analysis run / review
    ANALYSIS_RUN_LIST = "analysis_run.list"
    ANALYSIS_RUN_INITIAL_RESULTS_READ = "analysis_run.initial_results.read"
    ANALYSIS_REVIEW_QUEUE_READ = "analysis_review.queue.read"
    ANALYSIS_REVIEW_EVENTS_READ = "analysis_review.events.read"
    ANALYSIS_REVIEW_APPEND_EVENT = "analysis_review.append_event"
    ANALYSIS_REVIEW_APPLY = "analysis_review.apply"
    ANALYSIS_REVIEW_RESOLVE = "analysis_review.resolve"
    ANALYSIS_REVIEW_COMPARISON_READ = "analysis_review.comparison.read"
    # anomaly
    ANOMALY_CANDIDATE_LIST = "anomaly.candidate.list"
    ANOMALY_CANDIDATE_READ = "anomaly.candidate.read"
    ANOMALY_CANDIDATE_EVIDENCE_READ = "anomaly.candidate.evidence.read"
    # x resolution
    X_RESOLUTION_TASK_LIST = "x_resolution.task.list"
    X_RESOLUTION_TASK_PACKET_READ = "x_resolution.task.packet.read"
    X_RESOLUTION_AI_ASSIST_REQUEST = "x_resolution.ai_assist.request"
    X_RESOLUTION_AI_ASSIST_RESULT = "x_resolution.ai_assist.result"
    # governance
    GOVERNANCE_SUBMISSION_APPROVE = "governance.submission.approve"
    GOVERNANCE_SUBMISSION_REJECT = "governance.submission.reject"
    GOVERNANCE_INTEGRITY_VERIFY = "governance.integrity.verify"
    GOVERNANCE_REVIEW_QUEUE_READ = "governance.review_queue.read"
    GOVERNANCE_REVIEW_COMPARISON_READ = "governance.review_comparison.read"
    # rollup snapshot
    ROLLUP_SNAPSHOT_CREATE = "rollup_snapshot.create"
    ROLLUP_SNAPSHOT_READY_FOR_REVIEW = "rollup_snapshot.ready_for_review"
    ROLLUP_SNAPSHOT_APPROVE = "rollup_snapshot.approve"
    ROLLUP_SNAPSHOT_REVOKE_APPROVAL = "rollup_snapshot.revoke_approval"
    ROLLUP_SNAPSHOT_PUBLISH = "rollup_snapshot.publish"
    ROLLUP_SNAPSHOT_DECISION_RECEIPT_READ = "rollup_snapshot.decision_receipt.read"
    ROLLUP_SNAPSHOT_DECISION_ATTEMPT_READ = "rollup_snapshot.decision_attempt.read"
    ROLLUP_SNAPSHOT_DECISION_EVIDENCE_READ = "rollup_snapshot.decision_evidence.read"
    ROLLUP_SNAPSHOT_RETRACT = "rollup_snapshot.retract"
    ROLLUP_SNAPSHOT_SUPERSEDE = "rollup_snapshot.supersede"


# Sentinel: action requires authentication but no specific tier.
ANY_AUTHENTICATED = "any_authenticated"
ANY_ASSIGNED_PRINCIPAL = "any_assigned_principal"

# v1 policy — a behavior-preserving snapshot of the gates that existed before the
# seam. Actions absent from this map were Tier-0-only. Phase 2 replaces this dict
# with the policy catalog; until then policy lives here, not inlined in routes.
_TIER_POLICY: dict[Action, "set[int] | str"] = {
    Action.PCF_SUBMISSION_SUBMIT: {1, 2},
    Action.PCF_STATUS_READ: ANY_ASSIGNED_PRINCIPAL,
    Action.PCF_DASHBOARD_READ: ANY_ASSIGNED_PRINCIPAL,
    Action.PCF_ROLLUP_READ: ANY_ASSIGNED_PRINCIPAL,
    # The single intentional behavior change in PR2: GET /verify was
    # unauthenticated; it now requires authentication and an assigned principal.
    # See authority-contracts.md §1.6.
    Action.GOVERNANCE_INTEGRITY_VERIFY: ANY_ASSIGNED_PRINCIPAL,
}
_DEFAULT_ALLOWED_TIERS = {0}
_DECISION_ATTEMPT_AUTHZ_ACTIONS = {
    Action.ROLLUP_SNAPSHOT_APPROVE,
    Action.ROLLUP_SNAPSHOT_PUBLISH,
    Action.ROLLUP_SNAPSHOT_RETRACT,
    Action.ROLLUP_SNAPSHOT_SUPERSEDE,
}

_INSUFFICIENT_TIER_DETAIL = "권한 수준(Tier)이 부족하여 이 작업에 접근할 수 없습니다."


def _allowed_for(action: Action) -> "set[int] | str":
    return _TIER_POLICY.get(action, _DEFAULT_ALLOWED_TIERS)


def describe_action_policy(action: Action) -> dict[str, object]:
    """Return the implementation-bound v1 authz policy descriptor for hashing."""

    allowed = _allowed_for(action)
    if isinstance(allowed, set):
        allowed_descriptor: dict[str, object] = {
            "mode": "tier_allowlist",
            "tiers": sorted(allowed),
        }
    else:
        allowed_descriptor = {
            "mode": allowed,
        }
    return {
        "action": action.value,
        "policy_source": "security.authz.v1",
        "allowed": allowed_descriptor,
    }


def require_action(action: Action):
    """FastAPI dependency factory authorizing the current principal for ``action``."""

    def dependency(
        request: Request = None,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user),
    ) -> User:
        if not _is_action_allowed(action, current_user):
            _record_denied_attempt_if_enabled(action, current_user, request, db)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=_INSUFFICIENT_TIER_DETAIL,
            )
        return current_user

    return dependency


def resolve_capabilities(current_user: User) -> list[Action]:
    """Return the v1 action hints allowed for the resolved runtime principal."""

    return [
        action
        for action in Action
        if _is_action_allowed(action, current_user)
    ]


def _is_action_allowed(action: Action, current_user: User) -> bool:
    allowed = _allowed_for(action)
    if allowed == ANY_AUTHENTICATED:
        return True
    if allowed == ANY_ASSIGNED_PRINCIPAL:
        return is_assigned_principal_tier(_principal_tier(current_user))
    return _principal_tier(current_user) in allowed


def _principal_tier(current_user: User) -> int | None:
    company = getattr(current_user, "company", None)
    return getattr(company, "tier_level", None)


def _record_denied_attempt_if_enabled(
    action: Action,
    current_user: User,
    request: Request | None,
    db: Session,
) -> None:
    if action not in _DECISION_ATTEMPT_AUTHZ_ACTIONS or request is None or not isinstance(db, Session):
        return

    subject_id = request.path_params.get("snapshot_id")
    if not subject_id:
        return

    try:
        DecisionAttemptService.record_authz_denied_attempt(
            db,
            action=action.value,
            subject_type="RollupSnapshot",
            subject_id=subject_id,
            actor=current_user,
            request_path=request.url.path,
            request_method=request.method,
        )
        db.commit()
    except Exception:
        db.rollback()
