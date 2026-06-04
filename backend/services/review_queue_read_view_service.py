from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from services.analysis_runtime_service import AnalysisRuntimeService
from services.review_queue_projection_service import ReviewQueueProjectionService
from services.review_runtime_context_service import ReviewRuntimeContextService


REVIEW_QUEUE_READ_VIEW_SCHEMA_VERSION = "review_queue_read.v2"
NON_DEFAULT_RUNTIME_BUNDLE_REASON = "non_default_runtime_bundle"


class ReviewQueueReadViewService:
    @classmethod
    def list_items(cls, db: Session) -> dict[str, Any]:
        items = []
        for link in ReviewRuntimeContextService.list_all_runtime_links(db):
            projection = ReviewQueueProjectionService.from_runtime_link(db, link)
            items.append(cls.from_projection(projection))

        return {
            "items": items,
            "meta": {
                "schema_version": REVIEW_QUEUE_READ_VIEW_SCHEMA_VERSION,
                "endpoint_lifecycle": "canonical",
            },
        }

    @staticmethod
    def comparison_url(analysis_run_id: str, queue_item_id: str) -> str:
        return f"/api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}/comparison"

    @classmethod
    def comparison_action(
        cls,
        *,
        synthetic_bundle_id: str | None,
        analysis_run_id: str | None,
        queue_item_id: str | None,
    ) -> dict[str, Any]:
        if not analysis_run_id or not queue_item_id:
            return {"can_open_comparison": False}
        if synthetic_bundle_id != AnalysisRuntimeService.bundle_id_from_environment():
            return {
                "can_open_comparison": False,
                "comparison_disabled_reason": NON_DEFAULT_RUNTIME_BUNDLE_REASON,
            }
        return {
            "can_open_comparison": True,
            "comparison_url": cls.comparison_url(analysis_run_id, queue_item_id),
        }

    @classmethod
    def from_projection(cls, projection: dict[str, Any]) -> dict[str, Any]:
        observation = projection["observation"]
        runtime_status = projection.get("runtime_status") or {}
        target = projection["target"]
        runtime_ref = projection["runtime_ref"]
        analysis_run_id = runtime_ref.get("analysis_run_id")
        queue_item_id = runtime_ref.get("queue_item_id")
        comparison_action = cls.comparison_action(
            synthetic_bundle_id=runtime_ref.get("synthetic_bundle_id"),
            analysis_run_id=analysis_run_id,
            queue_item_id=queue_item_id,
        )
        actions = {
            **comparison_action,
            "can_request_evidence": observation["decision"]
            in {"evidence_required", "new_catalog_candidate"},
            "can_apply_result": runtime_status.get("resolution_status") not in {"RESOLVED"},
        }

        return {
            "id": projection["identity"]["review_item_id"],
            "runtime_ref": runtime_ref,
            "target": target,
            "observation": {
                "field_path": observation["field_path"],
                "field_label": target.get("field_label"),
                "raw_value": observation["raw_value"],
                "normalized_value": observation.get("normalized_value"),
                "engine": observation.get("engine", "analysis_runtime"),
                "decision": observation["decision"],
                "candidate_json": observation.get("candidate_json") or [],
                "confidence": observation.get("confidence"),
                "ai_status": observation.get("ai_status", "not_run"),
            },
            "status": {
                "review_status": runtime_status.get("review_status"),
                "resolution_status": runtime_status.get("resolution_status"),
                "source": runtime_status.get("source", "analysis_review_event_projection"),
            },
            "actions": actions,
            "meta": {
                "schema_version": REVIEW_QUEUE_READ_VIEW_SCHEMA_VERSION,
                "source": "runtime_projection",
            },
        }
