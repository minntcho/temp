from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Query, Session

from database.models import AnalysisReviewQueueItem, AnalysisRun, InitialAnalysisResult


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
        return [
            review_queue_item_to_dict(row)
            for row in query.filter(AnalysisReviewQueueItem.analysis_run_id == analysis_run_id)
            .order_by(AnalysisReviewQueueItem.queue_item_id)
            .all()
        ]

    def get_review_queue_item(self, analysis_run_id: str, queue_item_id: str) -> dict[str, str]:
        for queue_item in self.list_review_queue_items(analysis_run_id):
            if queue_item["queue_item_id"] == queue_item_id:
                return queue_item
        raise KeyError(f"review queue item not found: {queue_item_id}")

    def _scoped(self, query: Query) -> Query:
        if self.bundle_id is None:
            return query
        entity = query.column_descriptions[0]["entity"]
        return query.filter(entity.synthetic_bundle_id == self.bundle_id)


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
