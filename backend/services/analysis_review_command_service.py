from __future__ import annotations

from pydantic import BaseModel
from sqlalchemy.orm import Query, Session

from database.models import (
    AnalysisAppliedResult,
    AnalysisReviewEvent,
    AnalysisReviewQueueItem,
)
from services.analysis_db_service import applied_result_to_dict, review_event_to_dict


class InvalidAnalysisReviewTransition(ValueError):
    pass


class ReviewEventCommand(BaseModel):
    reviewer_id: str
    action: str
    review_status: str
    resolution_status: str
    review_reason: str
    comment: str = ""
    created_at: str


class AppliedResultCommand(BaseModel):
    applied_value: str
    applied_unit: str
    applied_policy: str
    applied_by: str
    applied_at: str


class ResolveReviewItemCommand(BaseModel):
    reviewer_id: str
    action: str
    review_status: str
    resolution_status: str
    review_reason: str
    comment: str = ""
    created_at: str
    applied_result: AppliedResultCommand | None = None


REVIEW_ACTION_TRANSITIONS: dict[str, tuple[str, str, bool]] = {
    "ACCEPT_PROXY": ("ACCEPTED_EXCEPTION", "RESOLVED", True),
    "APPROVE_SUBMISSION": ("HUMAN_CONFIRMED", "RESOLVED", True),
    "CORRECT_VALUE": ("CORRECTED", "RESOLVED", True),
    "REJECT_SUBMISSION": ("NEEDS_EVIDENCE", "RFI_PENDING", False),
    "REQUEST_EVIDENCE": ("NEEDS_EVIDENCE", "RFI_PENDING", False),
}


class AnalysisReviewCommandService:
    def __init__(self, db: Session, *, bundle_id: str | None = None, autocommit: bool = True) -> None:
        self.db = db
        self.bundle_id = bundle_id
        self.autocommit = autocommit

    def append_review_event(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        event: ReviewEventCommand,
    ) -> dict[str, str]:
        try:
            self._get_queue_item(analysis_run_id, queue_item_id)
            self._validate_review_event_command(event)
            review_event = AnalysisReviewEvent(
                synthetic_bundle_id=self._required_bundle_id(),
                review_event_id=f"REV-{self._next_scoped_sequence(AnalysisReviewEvent, 'review_event_id', 'REV'):04d}",
                analysis_run_id=analysis_run_id,
                queue_item_id=queue_item_id,
                reviewer_id=event.reviewer_id,
                action=event.action,
                review_status=event.review_status,
                resolution_status=event.resolution_status,
                review_reason=event.review_reason,
                comment=event.comment,
                created_at=event.created_at,
            )
            self.db.add(review_event)
            self._persist(review_event)
            return review_event_to_dict(review_event)
        except Exception:
            self.db.rollback()
            raise

    def append_applied_result(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        result: AppliedResultCommand,
    ) -> dict[str, str]:
        try:
            queue_item = self._get_queue_item(analysis_run_id, queue_item_id)
            self._require_resolved_review_state(queue_item)

            applied_result = AnalysisAppliedResult(
                synthetic_bundle_id=self._required_bundle_id(),
                applied_id=f"APP-{self._next_scoped_sequence(AnalysisAppliedResult, 'applied_id', 'APP'):04d}",
                analysis_run_id=analysis_run_id,
                queue_item_id=queue_item_id,
                initial_result_id=queue_item.initial_result_id,
                applied_value=result.applied_value,
                applied_unit=result.applied_unit,
                applied_policy=result.applied_policy,
                applied_by=result.applied_by,
                applied_at=result.applied_at,
            )
            self.db.add(applied_result)
            self._persist(applied_result)
            return applied_result_to_dict(applied_result)
        except Exception:
            self.db.rollback()
            raise

    def resolve_review_item(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        command: ResolveReviewItemCommand,
    ) -> dict[str, dict[str, str] | None]:
        try:
            queue_item = self._get_queue_item(analysis_run_id, queue_item_id)
            self._validate_resolution_command(command)
            review_event = AnalysisReviewEvent(
                synthetic_bundle_id=self._required_bundle_id(),
                review_event_id=f"REV-{self._next_scoped_sequence(AnalysisReviewEvent, 'review_event_id', 'REV'):04d}",
                analysis_run_id=analysis_run_id,
                queue_item_id=queue_item_id,
                reviewer_id=command.reviewer_id,
                action=command.action,
                review_status=command.review_status,
                resolution_status=command.resolution_status,
                review_reason=command.review_reason,
                comment=command.comment,
                created_at=command.created_at,
            )
            self.db.add(review_event)

            applied_result = None
            if command.applied_result is not None:
                if command.resolution_status != "RESOLVED":
                    raise InvalidAnalysisReviewTransition(
                        "applied result requires RESOLVED review resolution; "
                        f"current resolution is {command.resolution_status}"
                    )
                applied_result = AnalysisAppliedResult(
                    synthetic_bundle_id=self._required_bundle_id(),
                    applied_id=f"APP-{self._next_scoped_sequence(AnalysisAppliedResult, 'applied_id', 'APP'):04d}",
                    analysis_run_id=analysis_run_id,
                    queue_item_id=queue_item_id,
                    initial_result_id=queue_item.initial_result_id,
                    applied_value=command.applied_result.applied_value,
                    applied_unit=command.applied_result.applied_unit,
                    applied_policy=command.applied_result.applied_policy,
                    applied_by=command.applied_result.applied_by,
                    applied_at=command.applied_result.applied_at,
                )
                self.db.add(applied_result)

            self._persist(review_event, *([applied_result] if applied_result is not None else []))
            return {
                "review_event": review_event_to_dict(review_event),
                "applied_result": applied_result_to_dict(applied_result) if applied_result is not None else None,
            }
        except Exception:
            self.db.rollback()
            raise

    def _get_queue_item(self, analysis_run_id: str, queue_item_id: str) -> AnalysisReviewQueueItem:
        queue_item = (
            self._scoped(self.db.query(AnalysisReviewQueueItem))
            .filter(
                AnalysisReviewQueueItem.analysis_run_id == analysis_run_id,
                AnalysisReviewQueueItem.queue_item_id == queue_item_id,
            )
            .first()
        )
        if queue_item is None:
            raise KeyError(f"review queue item not found: {queue_item_id}")
        return queue_item

    def _require_resolved_review_state(self, queue_item: AnalysisReviewQueueItem) -> None:
        review_status, resolution_status = self._projected_review_state(queue_item)
        if resolution_status != "RESOLVED":
            raise InvalidAnalysisReviewTransition(
                "apply requires a RESOLVED review state; "
                f"current state is {review_status}/{resolution_status}"
            )

    def _projected_review_state(self, queue_item: AnalysisReviewQueueItem) -> tuple[str, str]:
        latest_event = (
            self._scoped(self.db.query(AnalysisReviewEvent))
            .filter(
                AnalysisReviewEvent.analysis_run_id == queue_item.analysis_run_id,
                AnalysisReviewEvent.queue_item_id == queue_item.queue_item_id,
            )
            .order_by(AnalysisReviewEvent.review_event_id.desc())
            .first()
        )
        if latest_event is not None:
            return latest_event.review_status, latest_event.resolution_status
        return queue_item.review_status, queue_item.resolution_status

    def _validate_review_event_command(self, event: ReviewEventCommand) -> None:
        self._validate_review_transition(
            action=event.action,
            review_status=event.review_status,
            resolution_status=event.resolution_status,
            has_applied_result=False,
        )

    def _validate_resolution_command(self, command: ResolveReviewItemCommand) -> None:
        self._validate_review_transition(
            action=command.action,
            review_status=command.review_status,
            resolution_status=command.resolution_status,
            has_applied_result=command.applied_result is not None,
        )

    def _validate_review_transition(
        self,
        *,
        action: str,
        review_status: str,
        resolution_status: str,
        has_applied_result: bool,
    ) -> None:
        action = action.upper()
        transition = REVIEW_ACTION_TRANSITIONS.get(action)
        if transition is None:
            return

        expected_review_status, expected_resolution_status, allows_applied_result = transition
        if (review_status, resolution_status) != (
            expected_review_status,
            expected_resolution_status,
        ):
            raise InvalidAnalysisReviewTransition(
                f"{action} requires {expected_review_status}/{expected_resolution_status}; "
                f"got {review_status}/{resolution_status}"
            )
        if has_applied_result and not allows_applied_result:
            raise InvalidAnalysisReviewTransition(f"{action} does not allow applied result")

    def _scoped(self, query: Query) -> Query:
        if self.bundle_id is None:
            return query
        entity = query.column_descriptions[0]["entity"]
        return query.filter(entity.synthetic_bundle_id == self.bundle_id)

    def _required_bundle_id(self) -> str:
        if self.bundle_id is None:
            raise ValueError("bundle_id is required for DB-backed analysis writes")
        return self.bundle_id

    def _persist(self, *rows: object) -> None:
        if self.autocommit:
            self.db.commit()
            for row in rows:
                self.db.refresh(row)
            return
        self.db.flush()

    def _next_scoped_sequence(self, entity: type, id_attribute: str, prefix: str) -> int:
        max_sequence = 0
        id_prefix = f"{prefix}-"
        for row in self._scoped(self.db.query(entity)).all():
            value = str(getattr(row, id_attribute))
            if not value.startswith(id_prefix):
                continue
            sequence_text = value.removeprefix(id_prefix)
            if sequence_text.isdigit():
                max_sequence = max(max_sequence, int(sequence_text))
        return max_sequence + 1
