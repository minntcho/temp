from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from database.models import ValidationLog
from services.review_runtime_context_service import ReviewRuntimeContextService, ReviewRuntimeLink


REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION = "review_queue_projection.v1"


class ReviewQueueProjectionService:
    @classmethod
    def from_runtime_link(
        cls,
        db: Session,
        runtime_link: ReviewRuntimeLink,
    ) -> dict[str, Any]:
        from services.analysis_db_service import AnalysisDbReadService

        read_service = AnalysisDbReadService(db, bundle_id=runtime_link.synthetic_bundle_id)
        queue_item = read_service.get_review_queue_item(
            runtime_link.analysis_run_id,
            runtime_link.queue_item_id,
        )
        initial_result = cls._initial_result_for_runtime_link(
            read_service=read_service,
            runtime_link=runtime_link,
            queue_item=queue_item,
        )

        return {
            "identity": cls._runtime_identity(runtime_link),
            "runtime_ref": cls._runtime_ref_from_link(runtime_link, queue_item),
            "target": cls._target_from_runtime_link(runtime_link),
            "observation": cls._runtime_observation(
                runtime_link=runtime_link,
                queue_item=queue_item,
                initial_result=initial_result,
            ),
            "runtime_status": cls._runtime_status_from_queue_item(queue_item),
            "legacy_bridge": cls._legacy_bridge_from_runtime_link(runtime_link),
            "projection_meta": cls._runtime_projection_meta(queue_item),
        }

    @classmethod
    def from_validation_log(
        cls,
        log: ValidationLog,
        *,
        db: Session | None = None,
        runtime_link: ReviewRuntimeLink | None = None,
    ) -> dict[str, Any]:
        display_payload, payload_source = cls._display_payload_from_validation_log(log)
        if db is not None and runtime_link is None:
            runtime_link = cls._runtime_link_for_legacy_review_item(db, log.log_id)

        return {
            "identity": cls._identity(log),
            "runtime_ref": cls._runtime_ref(log, runtime_link),
            "target": cls._target(log, display_payload, runtime_link),
            "observation": display_payload,
            "runtime_status": cls._runtime_status(db, runtime_link),
            "legacy_bridge": cls._legacy_bridge(log),
            "projection_meta": cls._projection_meta(log, payload_source),
        }

    @classmethod
    def legacy_flat_from_validation_log(
        cls,
        log: ValidationLog,
        *,
        db: Session | None = None,
        runtime_link: ReviewRuntimeLink | None = None,
    ) -> dict[str, Any]:
        projection = cls.from_validation_log(log, db=db, runtime_link=runtime_link)
        return cls.legacy_flat_from_projection(projection)

    @staticmethod
    def legacy_flat_from_projection(projection: dict[str, Any]) -> dict[str, Any]:
        runtime_ref = projection["runtime_ref"]
        target = projection["target"]
        legacy_bridge = projection["legacy_bridge"]
        projection_meta = projection["projection_meta"]
        runtime_status = projection["runtime_status"]

        item = dict(projection["observation"])
        item["review_item_id"] = legacy_bridge["legacy_validation_log_id"]
        item["sub_id"] = target["sub_id"]
        item["queue_status"] = legacy_bridge["queue_status"]
        item["created_at"] = projection_meta["created_at"]
        item["synthetic_bundle_id"] = runtime_ref["synthetic_bundle_id"]
        item["analysis_run_id"] = runtime_ref["analysis_run_id"]
        item["queue_item_id"] = runtime_ref["queue_item_id"]
        item["bridge_status"] = legacy_bridge["bridge_status"]
        item["bridge_status_source"] = legacy_bridge["source"]
        if runtime_status:
            item["review_status"] = runtime_status["review_status"]
            item["resolution_status"] = runtime_status["resolution_status"]
            item["runtime_status_source"] = runtime_status["source"]
        return item

    @staticmethod
    def _display_payload_from_validation_log(log: ValidationLog) -> tuple[dict[str, Any], str]:
        try:
            return json.loads(log.rfi_template_draft or "{}"), "validation_log_rfi_template_draft"
        except json.JSONDecodeError:
            return (
                {
                    "field_path": "unknown",
                    "raw_value": log.raw_input,
                    "engine": "legacy",
                    "decision": log.status or "open",
                    "candidate_json": [],
                    "confidence": None,
                    "ai_status": "not_run",
                },
                "validation_log_fallback",
            )

    @staticmethod
    def _initial_result_for_runtime_link(
        *,
        read_service: Any,
        runtime_link: ReviewRuntimeLink,
        queue_item: dict[str, Any],
    ) -> dict[str, Any]:
        if (
            runtime_link.initial_result_id is not None
            and runtime_link.initial_result_id != queue_item["initial_result_id"]
        ):
            raise ValueError(
                "initial_result_id mismatch for runtime link "
                f"{runtime_link.queue_item_id}: link={runtime_link.initial_result_id}, "
                f"queue_item={queue_item['initial_result_id']}"
            )
        expected_initial_result_id = runtime_link.initial_result_id or queue_item["initial_result_id"]
        for initial_result in read_service.list_initial_results(runtime_link.analysis_run_id):
            if initial_result["initial_result_id"] == expected_initial_result_id:
                return initial_result
        raise KeyError(f"initial analysis result not found: {expected_initial_result_id}")

    @staticmethod
    def _runtime_identity(runtime_link: ReviewRuntimeLink) -> dict[str, Any]:
        return {
            "review_item_id": (
                "runtime:"
                f"{runtime_link.synthetic_bundle_id}:"
                f"{runtime_link.analysis_run_id}:"
                f"{runtime_link.queue_item_id}"
            ),
            "legacy_validation_log_id": runtime_link.legacy_validation_log_id,
            "source": "analysis_review_queue_item",
            "projection_schema_version": REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
        }

    @staticmethod
    def _runtime_ref_from_link(
        runtime_link: ReviewRuntimeLink,
        queue_item: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "synthetic_bundle_id": runtime_link.synthetic_bundle_id,
            "analysis_run_id": runtime_link.analysis_run_id,
            "queue_item_id": runtime_link.queue_item_id,
            "initial_result_id": runtime_link.initial_result_id or queue_item["initial_result_id"],
        }

    @staticmethod
    def _target_from_runtime_link(runtime_link: ReviewRuntimeLink) -> dict[str, Any]:
        return {
            "sub_id": runtime_link.sub_id,
            "activity_id": runtime_link.activity_id,
            "field_path": runtime_link.field_path,
            "field_label": None,
        }

    @staticmethod
    def _runtime_observation(
        *,
        runtime_link: ReviewRuntimeLink,
        queue_item: dict[str, Any],
        initial_result: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "field_path": runtime_link.field_path or initial_result["metric"],
            "raw_value": initial_result["raw_value"],
            "normalized_value": initial_result["normalized_value"],
            "engine": "analysis_runtime",
            "decision": initial_result["reason_code"],
            "candidate_json": [],
            "confidence": float_or_none(initial_result["score"]),
            "ai_status": "not_run",
            "auto_status": queue_item["auto_status"],
            "severity": initial_result["severity"],
            "item_type": queue_item["item_type"],
            "target_type": queue_item["target_type"],
            "target_id": queue_item["target_id"],
        }

    @staticmethod
    def _runtime_status_from_queue_item(queue_item: dict[str, Any]) -> dict[str, str]:
        return {
            "review_status": queue_item["review_status"],
            "resolution_status": queue_item["resolution_status"],
            "source": "analysis_review_event_projection",
        }

    @staticmethod
    def _legacy_bridge_from_runtime_link(runtime_link: ReviewRuntimeLink) -> dict[str, Any]:
        return {
            "legacy_validation_log_id": runtime_link.legacy_validation_log_id,
            "bridge_status": None,
            "queue_status": None,
            "source": None,
            "deprecated": True,
        }

    @staticmethod
    def _runtime_projection_meta(queue_item: dict[str, Any]) -> dict[str, Any]:
        return {
            "schema_version": REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
            "payload_source": "analysis_runtime_initial_result",
            "created_at": queue_item["created_at"],
        }

    @staticmethod
    def _runtime_link_for_legacy_review_item(
        db: Session,
        review_item_id: int | None,
    ) -> ReviewRuntimeLink | None:
        if review_item_id is None:
            return None
        context = ReviewRuntimeContextService.get_legacy_review_item_context(db, review_item_id)
        return context.link if context else None

    @staticmethod
    def _identity(log: ValidationLog) -> dict[str, Any]:
        legacy_id = log.log_id
        return {
            "review_item_id": f"legacy:{legacy_id}" if legacy_id is not None else None,
            "legacy_validation_log_id": legacy_id,
            "source": "legacy_validation_log",
            "projection_schema_version": REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
        }

    @staticmethod
    def _runtime_ref(
        log: ValidationLog,
        runtime_link: ReviewRuntimeLink | None,
    ) -> dict[str, Any]:
        return {
            "synthetic_bundle_id": (
                runtime_link.synthetic_bundle_id if runtime_link else log.synthetic_bundle_id
            ),
            "analysis_run_id": runtime_link.analysis_run_id if runtime_link else log.analysis_run_id,
            "queue_item_id": runtime_link.queue_item_id if runtime_link else log.queue_item_id,
            "initial_result_id": runtime_link.initial_result_id if runtime_link else None,
        }

    @staticmethod
    def _target(
        log: ValidationLog,
        display_payload: dict[str, Any],
        runtime_link: ReviewRuntimeLink | None,
    ) -> dict[str, Any]:
        field_path = display_payload.get("field_path")
        if runtime_link is not None and runtime_link.field_path:
            field_path = runtime_link.field_path
        return {
            "sub_id": runtime_link.sub_id if runtime_link else log.sub_id,
            "activity_id": runtime_link.activity_id if runtime_link else None,
            "field_path": field_path,
            "field_label": display_payload.get("field_label"),
        }

    @staticmethod
    def _runtime_status(
        db: Session | None,
        runtime_link: ReviewRuntimeLink | None,
    ) -> dict[str, str]:
        if db is None or runtime_link is None:
            return {}

        from services.analysis_db_service import AnalysisDbReadService

        try:
            queue_item = (
                AnalysisDbReadService(db, bundle_id=runtime_link.synthetic_bundle_id)
                .get_review_queue_item(runtime_link.analysis_run_id, runtime_link.queue_item_id)
            )
        except KeyError:
            return {}

        return {
            "review_status": queue_item["review_status"],
            "resolution_status": queue_item["resolution_status"],
            "source": "analysis_review_event_projection",
        }

    @staticmethod
    def _legacy_bridge(log: ValidationLog) -> dict[str, Any]:
        return {
            "legacy_validation_log_id": log.log_id,
            "bridge_status": log.status,
            "queue_status": log.status,
            "source": "validation_log",
            "deprecated": True,
        }

    @staticmethod
    def _projection_meta(log: ValidationLog, payload_source: str) -> dict[str, Any]:
        return {
            "schema_version": REVIEW_QUEUE_PROJECTION_SCHEMA_VERSION,
            "payload_source": payload_source,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }


def float_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)
