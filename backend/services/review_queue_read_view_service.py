from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from services.review_queue_projection_service import ReviewQueueProjectionService
from services.review_runtime_context_service import ReviewRuntimeContextService


REVIEW_QUEUE_READ_VIEW_SCHEMA_VERSION = "review_queue_read.v2"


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
                "endpoint_lifecycle": "transitional",
                "canonical_target": "/api/governance/review-queue",
            },
        }

    @staticmethod
    def from_projection(projection: dict[str, Any]) -> dict[str, Any]:
        observation = projection["observation"]
        runtime_status = projection.get("runtime_status") or {}
        target = projection["target"]
        runtime_ref = projection["runtime_ref"]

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
            "actions": {
                "can_open_comparison": bool(
                    runtime_ref.get("analysis_run_id") and runtime_ref.get("queue_item_id")
                ),
                "can_request_evidence": observation["decision"]
                in {"evidence_required", "new_catalog_candidate"},
                "can_apply_result": runtime_status.get("resolution_status") not in {"RESOLVED"},
            },
            "meta": {
                "schema_version": REVIEW_QUEUE_READ_VIEW_SCHEMA_VERSION,
                "source": "runtime_projection",
            },
        }
