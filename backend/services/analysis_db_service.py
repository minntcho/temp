from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Query, Session

from database.models import (
    AnalysisAppliedResult,
    AnalysisReviewEvent,
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
)


class AnalysisDbReadService:
    def __init__(self, db: Session, *, bundle_id: str | None = None) -> None:
        self.db = db
        self.bundle_id = bundle_id

    def list_runs(self) -> list[dict[str, str]]:
        query = self._scoped(self.db.query(AnalysisRun))
        return [
            analysis_run_to_dict(row)
            for row in query.order_by(AnalysisRun.analysis_run_id).all()
        ]

    def get_run(self, analysis_run_id: str) -> dict[str, str]:
        query = self._scoped(self.db.query(AnalysisRun))
        row = query.filter(AnalysisRun.analysis_run_id == analysis_run_id).first()
        if row is None:
            raise KeyError(f"analysis run not found: {analysis_run_id}")
        return analysis_run_to_dict(row)

    def list_initial_results(self, analysis_run_id: str) -> list[dict[str, str]]:
        self.get_run(analysis_run_id)
        query = self._scoped(self.db.query(InitialAnalysisResult))
        return [
            initial_result_to_dict(row)
            for row in query.filter(InitialAnalysisResult.analysis_run_id == analysis_run_id)
            .order_by(InitialAnalysisResult.initial_result_id)
            .all()
        ]

    def list_review_queue_items(self, analysis_run_id: str) -> list[dict[str, str]]:
        self.get_run(analysis_run_id)
        query = self._scoped(self.db.query(AnalysisReviewQueueItem))
        latest_events = self._latest_review_events_by_queue_item(analysis_run_id)
        queue_items = []
        for row in (
            query.filter(AnalysisReviewQueueItem.analysis_run_id == analysis_run_id)
            .order_by(AnalysisReviewQueueItem.queue_item_id)
            .all()
        ):
            queue_item = review_queue_item_to_dict(row)
            latest_event = latest_events.get(queue_item["queue_item_id"])
            if latest_event:
                queue_item = {
                    **queue_item,
                    "review_status": latest_event["review_status"],
                    "resolution_status": latest_event["resolution_status"],
                }
            queue_items.append(queue_item)
        return queue_items

    def get_review_queue_item(self, analysis_run_id: str, queue_item_id: str) -> dict[str, str]:
        for queue_item in self.list_review_queue_items(analysis_run_id):
            if queue_item["queue_item_id"] == queue_item_id:
                return queue_item
        raise KeyError(f"review queue item not found: {queue_item_id}")

    def list_review_events(self, analysis_run_id: str, queue_item_id: str) -> list[dict[str, str]]:
        self.get_review_queue_item(analysis_run_id, queue_item_id)
        query = self._scoped(self.db.query(AnalysisReviewEvent))
        return [
            review_event_to_dict(row)
            for row in query.filter(
                AnalysisReviewEvent.analysis_run_id == analysis_run_id,
                AnalysisReviewEvent.queue_item_id == queue_item_id,
            )
            .order_by(AnalysisReviewEvent.review_event_id)
            .all()
        ]

    def append_review_event(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        event: dict[str, str],
    ) -> dict[str, str]:
        self.get_review_queue_item(analysis_run_id, queue_item_id)
        review_event = AnalysisReviewEvent(
            synthetic_bundle_id=self._required_bundle_id(),
            review_event_id=f"REV-{self._next_scoped_sequence(AnalysisReviewEvent, 'review_event_id', 'REV'):04d}",
            analysis_run_id=analysis_run_id,
            queue_item_id=queue_item_id,
            reviewer_id=event["reviewer_id"],
            action=event["action"],
            review_status=event["review_status"],
            resolution_status=event["resolution_status"],
            review_reason=event["review_reason"],
            comment=event.get("comment", ""),
            created_at=event["created_at"],
        )
        self.db.add(review_event)
        self.db.commit()
        self.db.refresh(review_event)
        return review_event_to_dict(review_event)

    def append_applied_result(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        result: dict[str, str],
    ) -> dict[str, str]:
        queue_item = self.get_review_queue_item(analysis_run_id, queue_item_id)
        applied_result = AnalysisAppliedResult(
            synthetic_bundle_id=self._required_bundle_id(),
            applied_id=f"APP-{self._next_scoped_sequence(AnalysisAppliedResult, 'applied_id', 'APP'):04d}",
            analysis_run_id=analysis_run_id,
            queue_item_id=queue_item_id,
            initial_result_id=queue_item["initial_result_id"],
            applied_value=result["applied_value"],
            applied_unit=result["applied_unit"],
            applied_policy=result["applied_policy"],
            applied_by=result["applied_by"],
            applied_at=result["applied_at"],
        )
        self.db.add(applied_result)
        self.db.commit()
        self.db.refresh(applied_result)
        return applied_result_to_dict(applied_result)

    def get_review_queue_comparison(self, analysis_run_id: str, queue_item_id: str) -> dict[str, str]:
        queue_item = self.get_review_queue_item(analysis_run_id, queue_item_id)
        initial_result = self._get_initial_result(analysis_run_id, queue_item["initial_result_id"])
        applied_result = self._latest_applied_result(analysis_run_id, queue_item_id)

        initial_value = self._initial_comparison_value(initial_result)
        initial_policy = "PROXY_USED" if initial_result.get("proxy_used") == "true" else initial_result["auto_status"]
        final_value = applied_result["applied_value"] if applied_result else ""
        applied_policy = applied_result["applied_policy"] if applied_result else ""

        difference_type = self._difference_type(
            initial_value=initial_value,
            final_value=final_value,
            applied_policy=applied_policy,
            review_status=queue_item["review_status"],
            resolution_status=queue_item["resolution_status"],
        )

        return {
            "queue_item_id": queue_item_id,
            "analysis_run_id": analysis_run_id,
            "initial_result_id": initial_result["initial_result_id"],
            "target_type": queue_item["target_type"],
            "target_id": queue_item["target_id"],
            "item_type": queue_item["item_type"],
            "raw_value": initial_result["raw_value"],
            "initial_value": initial_value,
            "initial_policy": initial_policy,
            "final_value": final_value,
            "applied_policy": applied_policy,
            "review_status": queue_item["review_status"],
            "resolution_status": queue_item["resolution_status"],
            "difference_type": difference_type,
            "difference_summary": self._difference_summary(difference_type, applied_policy),
        }

    def _scoped(self, query: Query) -> Query:
        if self.bundle_id is None:
            return query
        entity = query.column_descriptions[0]["entity"]
        return query.filter(entity.synthetic_bundle_id == self.bundle_id)

    def _required_bundle_id(self) -> str:
        if self.bundle_id is None:
            raise ValueError("bundle_id is required for DB-backed analysis writes")
        return self.bundle_id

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

    def _latest_review_events_by_queue_item(self, analysis_run_id: str) -> dict[str, dict[str, str]]:
        latest_events: dict[str, dict[str, str]] = {}
        query = self._scoped(self.db.query(AnalysisReviewEvent))
        for row in (
            query.filter(AnalysisReviewEvent.analysis_run_id == analysis_run_id)
            .order_by(AnalysisReviewEvent.review_event_id)
            .all()
        ):
            event = review_event_to_dict(row)
            latest_events[event["queue_item_id"]] = event
        return latest_events

    def _get_initial_result(self, analysis_run_id: str, initial_result_id: str) -> dict[str, str]:
        for initial_result in self.list_initial_results(analysis_run_id):
            if initial_result["initial_result_id"] == initial_result_id:
                return initial_result
        raise KeyError(f"initial analysis result not found: {initial_result_id}")

    def _latest_applied_result(self, analysis_run_id: str, queue_item_id: str) -> dict[str, str] | None:
        latest_result = None
        query = self._scoped(self.db.query(AnalysisAppliedResult))
        for row in (
            query.filter(
                AnalysisAppliedResult.analysis_run_id == analysis_run_id,
                AnalysisAppliedResult.queue_item_id == queue_item_id,
            )
            .order_by(AnalysisAppliedResult.applied_id)
            .all()
        ):
            latest_result = applied_result_to_dict(row)
        return latest_result

    @staticmethod
    def _initial_comparison_value(initial_result: dict[str, str]) -> str:
        if initial_result.get("proxy_used") == "true" and initial_result.get("proxy_value"):
            return initial_result["proxy_value"]
        return initial_result["normalized_value"]

    @staticmethod
    def _difference_type(
        *,
        initial_value: str,
        final_value: str,
        applied_policy: str,
        review_status: str,
        resolution_status: str,
    ) -> str:
        if applied_policy:
            if final_value == initial_value:
                return "NO_VALUE_CHANGE"
            return "CORRECTED_VALUE"
        if review_status == "NEEDS_EVIDENCE" or resolution_status == "RFI_PENDING":
            return "UNRESOLVED"
        return "NOT_APPLIED"

    @staticmethod
    def _difference_summary(difference_type: str, applied_policy: str) -> str:
        if difference_type == "NO_VALUE_CHANGE":
            return f"final value matches initial analysis via {applied_policy}"
        if difference_type == "CORRECTED_VALUE":
            return f"final value differs from initial analysis via {applied_policy}"
        if difference_type == "UNRESOLVED":
            return "review is waiting for evidence and no applied result exists"
        return "no applied result exists"


def analysis_run_to_dict(row: AnalysisRun) -> dict[str, str]:
    return {
        "analysis_run_id": row.analysis_run_id,
        "artifact_run_id": row.artifact_run_id,
        "profile_name": row.profile_name,
        "input_source": row.input_source,
        "started_at": row.started_at,
        "finished_at": row.finished_at,
        "status": row.status,
    }


def initial_result_to_dict(row: InitialAnalysisResult) -> dict[str, str]:
    return {
        "initial_result_id": row.initial_result_id,
        "analysis_run_id": row.analysis_run_id,
        "target_type": row.target_type,
        "target_id": row.target_id,
        "raw_value": string_or_blank(row.raw_value),
        "normalized_value": string_or_blank(row.normalized_value),
        "metric": row.metric,
        "auto_status": row.auto_status,
        "score": float_or_blank(row.score),
        "severity": row.severity,
        "reason_code": row.reason_code,
        "proxy_used": bool_to_csv_string(row.proxy_used),
        "proxy_value": string_or_blank(row.proxy_value),
        "proxy_reason": string_or_blank(row.proxy_reason),
        "created_at": row.created_at,
    }


def review_queue_item_to_dict(row: AnalysisReviewQueueItem) -> dict[str, str]:
    return {
        "queue_item_id": row.queue_item_id,
        "analysis_run_id": row.analysis_run_id,
        "initial_result_id": row.initial_result_id,
        "target_type": row.target_type,
        "target_id": row.target_id,
        "item_type": row.item_type,
        "auto_status": row.auto_status,
        "review_status": row.review_status,
        "resolution_status": row.resolution_status,
        "assigned_to": string_or_blank(row.assigned_to),
        "created_at": row.created_at,
    }


def review_event_to_dict(row: AnalysisReviewEvent) -> dict[str, str]:
    return {
        "review_event_id": row.review_event_id,
        "analysis_run_id": row.analysis_run_id,
        "queue_item_id": row.queue_item_id,
        "reviewer_id": row.reviewer_id,
        "action": row.action,
        "review_status": row.review_status,
        "resolution_status": row.resolution_status,
        "review_reason": string_or_blank(row.review_reason),
        "comment": string_or_blank(row.comment),
        "created_at": row.created_at,
    }


def applied_result_to_dict(row: AnalysisAppliedResult) -> dict[str, str]:
    return {
        "applied_id": row.applied_id,
        "analysis_run_id": row.analysis_run_id,
        "queue_item_id": row.queue_item_id,
        "initial_result_id": row.initial_result_id,
        "applied_value": string_or_blank(row.applied_value),
        "applied_unit": string_or_blank(row.applied_unit),
        "applied_policy": row.applied_policy,
        "applied_by": row.applied_by,
        "applied_at": row.applied_at,
    }


def string_or_blank(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def float_or_blank(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:g}"


def bool_to_csv_string(value: bool) -> str:
    return "true" if value else "false"
