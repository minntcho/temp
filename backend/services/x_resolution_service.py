from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from database.models import (
    AiAssistRequest,
    AiAssistResult,
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
    ValidationLog,
    XResolutionTask,
)
from services.review_queue_service import ReviewQueueService


X_RESOLUTION_INPUT_SNAPSHOT_SCHEMA_VERSION = "x_resolution_packet_input_snapshot.v1"


class XResolutionService:
    MATERIAL_FIELD_PATH = "activity_data.raw_input"
    MATERIAL_ALLOWED_ACTIONS = [
        "match_existing_governance_id",
        "register_alias",
        "create_new_governance_candidate",
        "request_evidence",
        "reject",
        "keep_proxy",
    ]

    @classmethod
    def create_ai_assist_request(
        cls,
        db: Session,
        *,
        task_id: str,
        bundle_id: str | None,
        purpose: str,
        requested_by: str,
    ) -> dict[str, Any]:
        clean_purpose = purpose.strip()
        if not clean_purpose:
            raise ValueError("AI assist purpose is required")

        task = cls._get_task(db, task_id=task_id, bundle_id=bundle_id)
        packet = cls.get_task_packet(db, task_id=task.task_id, bundle_id=task.synthetic_bundle_id)
        request = AiAssistRequest(
            synthetic_bundle_id=task.synthetic_bundle_id,
            request_id=cls._next_ai_assist_request_id(db, task.synthetic_bundle_id),
            task_id=task.task_id,
            target_type="x_resolution_task",
            purpose=clean_purpose,
            requested_by=requested_by,
            requested_at=datetime.utcnow().replace(microsecond=0).isoformat(),
            input_snapshot_id=packet["packet_hash"],
            status="queued",
            model_version="not_assigned",
            prompt_version="x_resolution_packet:v1",
            stale_reason=None,
        )
        task.ai_request_status = "queued"
        db.add(request)
        db.commit()
        db.refresh(request)
        db.refresh(task)
        return ai_assist_request_to_dict(request)

    @classmethod
    def create_ai_assist_result(
        cls,
        db: Session,
        *,
        request_id: str,
        bundle_id: str | None,
        result: dict[str, Any],
    ) -> dict[str, Any]:
        recommended_action = str(result["recommended_action"]).strip()
        if not recommended_action:
            raise ValueError("AI assist recommended_action is required")

        request = cls._get_ai_assist_request(db, request_id=request_id, bundle_id=bundle_id)
        task = cls._get_task(db, task_id=request.task_id, bundle_id=request.synthetic_bundle_id)
        assist_result = AiAssistResult(
            synthetic_bundle_id=request.synthetic_bundle_id,
            result_id=cls._next_ai_assist_result_id(db, request.synthetic_bundle_id),
            request_id=request.request_id,
            task_id=request.task_id,
            completed_at=datetime.utcnow().replace(microsecond=0).isoformat(),
            recommended_action=recommended_action,
            candidate_ranking=result["candidate_ranking"],
            evidence_backed_findings=result["evidence_backed_findings"],
            inferences=result["inferences"],
            missing_information=result["missing_information"],
            rfi_draft=result.get("rfi_draft"),
            warnings=result["warnings"],
        )
        request.status = "succeeded"
        request.stale_reason = None
        task.ai_request_status = "succeeded"
        db.add(assist_result)
        db.commit()
        db.refresh(assist_result)
        db.refresh(request)
        db.refresh(task)
        return ai_assist_result_to_dict(assist_result)

    @classmethod
    def list_tasks(
        cls,
        db: Session,
        *,
        x_type: str | None = None,
        review_status: str | None = None,
        bundle_id: str | None = None,
    ) -> list[dict[str, Any]]:
        query = db.query(XResolutionTask)
        if bundle_id:
            query = query.filter(XResolutionTask.synthetic_bundle_id == bundle_id)
        if x_type:
            query = query.filter(XResolutionTask.x_type == x_type)
        if review_status:
            query = query.filter(XResolutionTask.review_status == review_status)
        return [
            task_to_dict(row)
            for row in query.order_by(XResolutionTask.synthetic_bundle_id, XResolutionTask.task_id).all()
        ]

    @classmethod
    def get_task_packet(
        cls,
        db: Session,
        *,
        task_id: str,
        bundle_id: str | None = None,
    ) -> dict[str, Any]:
        task = cls._get_task(db, task_id=task_id, bundle_id=bundle_id)
        snapshot = stored_packet_input_snapshot(task) or cls._build_packet_input_snapshot(db, task)
        packet = cls._packet_from_input_snapshot(db, task, snapshot)
        return {
            "packet_hash": task.input_snapshot_hash_sha256 or packet_hash(snapshot),
            **packet,
        }

    @classmethod
    def create_material_tasks_for_review_items(
        cls,
        db: Session,
        review_items: list[dict[str, Any]],
        *,
        validation_logs: list[ValidationLog] | None = None,
    ) -> list[XResolutionTask]:
        tasks: list[XResolutionTask] = []
        next_sequences: dict[str, int] = {}
        legacy_logs_by_queue_key = validation_logs_by_queue_key(validation_logs or [])

        for review_item in review_items:
            failure_reason = cls.material_failure_reason(review_item)
            bundle_id = string_or_none(review_item.get("synthetic_bundle_id"))
            analysis_run_id = string_or_none(review_item.get("analysis_run_id"))
            queue_item_id = string_or_none(review_item.get("queue_item_id"))
            if failure_reason is None or not bundle_id or not analysis_run_id or not queue_item_id:
                continue
            if cls._existing_task_for_queue_item(db, bundle_id, analysis_run_id, queue_item_id) is not None:
                continue

            if bundle_id not in next_sequences:
                next_sequences[bundle_id] = cls._next_task_sequence(db, bundle_id)
            legacy_log = legacy_logs_by_queue_key.get((bundle_id, analysis_run_id, queue_item_id))

            task = XResolutionTask(
                synthetic_bundle_id=bundle_id,
                task_id=f"XRT-{next_sequences[bundle_id]:04d}",
                x_type="material",
                raw_value=string_or_none(review_item.get("raw_value")),
                target_governance_id_type="material_id",
                program_status=cls.program_status_for(failure_reason),
                failure_reason=failure_reason,
                candidate_count=len(review_item.get("candidate_json") or []),
                ai_recommendation=cls.ai_recommendation_for(failure_reason),
                ai_request_status="not_requested",
                review_status="pending",
                apply_status="not_applied",
                impact_level=cls.impact_level_for(review_item),
                analysis_run_id=analysis_run_id,
                queue_item_id=queue_item_id,
                validation_log_id=legacy_log.log_id if legacy_log else None,
                created_at=timestamp_from_log(legacy_log),
            )
            input_snapshot = cls._build_packet_input_snapshot(db, task, review_item=review_item)
            task.input_snapshot_schema_version = X_RESOLUTION_INPUT_SNAPSHOT_SCHEMA_VERSION
            task.input_snapshot_json = packet_json(input_snapshot)
            task.input_snapshot_hash_sha256 = packet_hash(input_snapshot)
            db.add(task)
            tasks.append(task)
            next_sequences[bundle_id] += 1

        return tasks

    @classmethod
    def material_failure_reason(cls, review_item: dict[str, Any]) -> str | None:
        if review_item.get("field_path") != cls.MATERIAL_FIELD_PATH:
            return None
        decision = str(review_item.get("decision", ""))
        if decision == "mapped_candidate":
            return None
        if decision == "evidence_required":
            return "evidence_required"
        if decision == "new_catalog_candidate":
            return "new_governance_candidate"
        candidates = review_item.get("candidate_json") or []
        if len(candidates) > 1:
            return "ambiguous_candidates"
        if len(candidates) == 1:
            return "low_confidence"
        return "no_candidate"

    @staticmethod
    def program_status_for(failure_reason: str) -> str:
        if failure_reason == "ambiguous_candidates":
            return "ambiguous"
        return "failed"

    @staticmethod
    def ai_recommendation_for(failure_reason: str) -> str:
        if failure_reason in {
            "evidence_required",
            "new_governance_candidate",
            "ambiguous_candidates",
            "no_candidate",
        }:
            return "recommended"
        return "not_needed"

    @staticmethod
    def impact_level_for(review_item: dict[str, Any]) -> str:
        if str(review_item.get("decision", "")) in {"new_catalog_candidate", "evidence_required"}:
            return "medium"
        return "low"

    @staticmethod
    def _existing_task_for_queue_item(
        db: Session,
        bundle_id: str,
        analysis_run_id: str,
        queue_item_id: str,
    ) -> XResolutionTask | None:
        return (
            db.query(XResolutionTask)
            .filter(
                XResolutionTask.synthetic_bundle_id == bundle_id,
                XResolutionTask.analysis_run_id == analysis_run_id,
                XResolutionTask.queue_item_id == queue_item_id,
            )
            .first()
        )

    @staticmethod
    def _get_task(db: Session, *, task_id: str, bundle_id: str | None) -> XResolutionTask:
        query = db.query(XResolutionTask).filter(XResolutionTask.task_id == task_id)
        if bundle_id:
            query = query.filter(XResolutionTask.synthetic_bundle_id == bundle_id)
        task = query.order_by(XResolutionTask.synthetic_bundle_id).first()
        if task is None:
            raise KeyError(f"x resolution task not found: {task_id}")
        return task

    @staticmethod
    def _get_validation_log(db: Session, task: XResolutionTask) -> ValidationLog | None:
        if task.validation_log_id is None:
            return None
        return db.query(ValidationLog).filter(ValidationLog.log_id == task.validation_log_id).first()

    @staticmethod
    def _get_analysis_run(db: Session, task: XResolutionTask) -> AnalysisRun | None:
        return (
            db.query(AnalysisRun)
            .filter(
                AnalysisRun.synthetic_bundle_id == task.synthetic_bundle_id,
                AnalysisRun.analysis_run_id == task.analysis_run_id,
            )
            .first()
        )

    @staticmethod
    def _get_queue_item(db: Session, task: XResolutionTask) -> AnalysisReviewQueueItem | None:
        return (
            db.query(AnalysisReviewQueueItem)
            .filter(
                AnalysisReviewQueueItem.synthetic_bundle_id == task.synthetic_bundle_id,
                AnalysisReviewQueueItem.analysis_run_id == task.analysis_run_id,
                AnalysisReviewQueueItem.queue_item_id == task.queue_item_id,
            )
            .first()
        )

    @staticmethod
    def _get_initial_result(
        db: Session,
        task: XResolutionTask,
        queue_item: AnalysisReviewQueueItem | None,
    ) -> InitialAnalysisResult | None:
        if queue_item is None:
            return None
        return (
            db.query(InitialAnalysisResult)
            .filter(
                InitialAnalysisResult.synthetic_bundle_id == task.synthetic_bundle_id,
                InitialAnalysisResult.analysis_run_id == task.analysis_run_id,
                InitialAnalysisResult.initial_result_id == queue_item.initial_result_id,
            )
            .first()
        )

    @staticmethod
    def _list_ai_assist_requests(db: Session, task: XResolutionTask) -> list[AiAssistRequest]:
        return (
            db.query(AiAssistRequest)
            .filter(
                AiAssistRequest.synthetic_bundle_id == task.synthetic_bundle_id,
                AiAssistRequest.task_id == task.task_id,
            )
            .order_by(AiAssistRequest.request_id)
            .all()
        )

    @staticmethod
    def _list_ai_assist_results(db: Session, task: XResolutionTask) -> list[AiAssistResult]:
        return (
            db.query(AiAssistResult)
            .filter(
                AiAssistResult.synthetic_bundle_id == task.synthetic_bundle_id,
                AiAssistResult.task_id == task.task_id,
            )
            .order_by(AiAssistResult.result_id)
            .all()
        )

    @staticmethod
    def _get_ai_assist_request(
        db: Session,
        *,
        request_id: str,
        bundle_id: str | None,
    ) -> AiAssistRequest:
        query = db.query(AiAssistRequest).filter(AiAssistRequest.request_id == request_id)
        if bundle_id:
            query = query.filter(AiAssistRequest.synthetic_bundle_id == bundle_id)
        request = query.order_by(AiAssistRequest.synthetic_bundle_id).first()
        if request is None:
            raise KeyError(f"ai assist request not found: {request_id}")
        return request

    @classmethod
    def _build_packet_input_snapshot(
        cls,
        db: Session,
        task: XResolutionTask,
        *,
        review_item: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if review_item is None:
            validation_log = cls._get_validation_log(db, task)
            review_item = ReviewQueueService.from_validation_log(validation_log) if validation_log else {}
        queue_item = cls._get_queue_item(db, task)
        initial_result = cls._get_initial_result(db, task, queue_item)
        analysis_run = cls._get_analysis_run(db, task)

        return packet_input_snapshot(
            {
                "task": task_to_dict(task),
                "raw_input": {
                    "raw_value": string_or_blank(task.raw_value),
                    "source_column": string_or_blank(review_item.get("field_path")),
                    "source_system": analysis_run.input_source if analysis_run else "",
                },
                "program_resolver": {
                    "program_status": task.program_status,
                    "failure_reason": task.failure_reason,
                    "candidate_count": task.candidate_count,
                    "ai_recommendation": task.ai_recommendation,
                },
                "review_item": review_item,
                "analysis_queue_item": queue_item_to_dict(queue_item) if queue_item else {},
                "initial_result": initial_result_to_dict(initial_result) if initial_result else {},
                "candidates": review_item.get("candidate_json") or [],
                "allowed_actions": cls.MATERIAL_ALLOWED_ACTIONS if task.x_type == "material" else [],
            }
        )

    @classmethod
    def _packet_from_input_snapshot(
        cls,
        db: Session,
        task: XResolutionTask,
        snapshot: dict[str, Any],
    ) -> dict[str, Any]:
        task_payload = dict(snapshot["task"])
        task_payload["ai_request_status"] = task.ai_request_status
        task_payload["review_status"] = task.review_status
        task_payload["apply_status"] = task.apply_status

        return {
            "task": task_payload,
            "raw_input": snapshot["raw_input"],
            "program_resolver": snapshot["program_resolver"],
            "review_item": snapshot["review_item"],
            "analysis_queue_item": snapshot["analysis_queue_item"],
            "initial_result": snapshot["initial_result"],
            "candidates": snapshot["candidates"],
            "allowed_actions": snapshot["allowed_actions"],
            "ai_assist_requests": [
                ai_assist_request_to_dict(row)
                for row in cls._list_ai_assist_requests(db, task)
            ],
            "ai_assist_results": [
                ai_assist_result_to_dict(row)
                for row in cls._list_ai_assist_results(db, task)
            ],
        }

    @staticmethod
    def _next_task_sequence(db: Session, bundle_id: str) -> int:
        max_sequence = 0
        for row in db.query(XResolutionTask).filter(XResolutionTask.synthetic_bundle_id == bundle_id).all():
            value = str(row.task_id)
            if not value.startswith("XRT-"):
                continue
            sequence_text = value.removeprefix("XRT-")
            if sequence_text.isdigit():
                max_sequence = max(max_sequence, int(sequence_text))
        return max_sequence + 1

    @staticmethod
    def _next_ai_assist_request_id(db: Session, bundle_id: str) -> str:
        max_sequence = 0
        for row in db.query(AiAssistRequest).filter(AiAssistRequest.synthetic_bundle_id == bundle_id).all():
            value = str(row.request_id)
            if not value.startswith("AIR-"):
                continue
            sequence_text = value.removeprefix("AIR-")
            if sequence_text.isdigit():
                max_sequence = max(max_sequence, int(sequence_text))
        return f"AIR-{max_sequence + 1:04d}"

    @staticmethod
    def _next_ai_assist_result_id(db: Session, bundle_id: str) -> str:
        max_sequence = 0
        for row in db.query(AiAssistResult).filter(AiAssistResult.synthetic_bundle_id == bundle_id).all():
            value = str(row.result_id)
            if not value.startswith("AIRR-"):
                continue
            sequence_text = value.removeprefix("AIRR-")
            if sequence_text.isdigit():
                max_sequence = max(max_sequence, int(sequence_text))
        return f"AIRR-{max_sequence + 1:04d}"


def timestamp_from_log(log: ValidationLog | None) -> str:
    if log is not None and log.created_at is not None:
        return log.created_at.replace(microsecond=0).isoformat()
    return datetime.utcnow().replace(microsecond=0).isoformat()


def string_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None


def string_or_blank(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def validation_logs_by_queue_key(
    validation_logs: list[ValidationLog],
) -> dict[tuple[str, str, str], ValidationLog]:
    result: dict[tuple[str, str, str], ValidationLog] = {}
    for log in validation_logs:
        if not log.synthetic_bundle_id or not log.analysis_run_id or not log.queue_item_id:
            continue
        key = (str(log.synthetic_bundle_id), str(log.analysis_run_id), str(log.queue_item_id))
        result.setdefault(key, log)
    return result


def task_to_dict(row: XResolutionTask) -> dict[str, Any]:
    return {
        "synthetic_bundle_id": row.synthetic_bundle_id,
        "task_id": row.task_id,
        "x_type": row.x_type,
        "raw_value": string_or_blank(row.raw_value),
        "target_governance_id_type": row.target_governance_id_type,
        "program_status": row.program_status,
        "failure_reason": row.failure_reason,
        "candidate_count": row.candidate_count,
        "ai_recommendation": row.ai_recommendation,
        "ai_request_status": row.ai_request_status,
        "review_status": row.review_status,
        "apply_status": row.apply_status,
        "impact_level": row.impact_level,
        "analysis_run_id": row.analysis_run_id,
        "queue_item_id": row.queue_item_id,
        "validation_log_id": row.validation_log_id,
        "created_at": row.created_at,
    }


def queue_item_to_dict(row: AnalysisReviewQueueItem) -> dict[str, Any]:
    return {
        "synthetic_bundle_id": row.synthetic_bundle_id,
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


def initial_result_to_dict(row: InitialAnalysisResult) -> dict[str, Any]:
    return {
        "synthetic_bundle_id": row.synthetic_bundle_id,
        "initial_result_id": row.initial_result_id,
        "analysis_run_id": row.analysis_run_id,
        "target_type": row.target_type,
        "target_id": row.target_id,
        "raw_value": string_or_blank(row.raw_value),
        "normalized_value": string_or_blank(row.normalized_value),
        "metric": row.metric,
        "auto_status": row.auto_status,
        "score": row.score,
        "severity": row.severity,
        "reason_code": row.reason_code,
        "proxy_used": row.proxy_used,
        "proxy_value": string_or_blank(row.proxy_value),
        "proxy_reason": string_or_blank(row.proxy_reason),
        "created_at": row.created_at,
    }


def ai_assist_request_to_dict(row: AiAssistRequest) -> dict[str, Any]:
    return {
        "synthetic_bundle_id": row.synthetic_bundle_id,
        "request_id": row.request_id,
        "task_id": row.task_id,
        "target_type": row.target_type,
        "purpose": row.purpose,
        "requested_by": row.requested_by,
        "requested_at": row.requested_at,
        "input_snapshot_id": row.input_snapshot_id,
        "status": row.status,
        "model_version": row.model_version,
        "prompt_version": row.prompt_version,
        "stale_reason": row.stale_reason,
    }


def ai_assist_result_to_dict(row: AiAssistResult) -> dict[str, Any]:
    return {
        "synthetic_bundle_id": row.synthetic_bundle_id,
        "result_id": row.result_id,
        "request_id": row.request_id,
        "task_id": row.task_id,
        "completed_at": row.completed_at,
        "recommended_action": row.recommended_action,
        "candidate_ranking": row.candidate_ranking,
        "evidence_backed_findings": row.evidence_backed_findings,
        "inferences": row.inferences,
        "missing_information": row.missing_information,
        "rfi_draft": string_or_blank(row.rfi_draft),
        "warnings": row.warnings,
    }


def packet_input_snapshot(packet: dict[str, Any]) -> dict[str, Any]:
    task = dict(packet["task"])
    for lifecycle_key in ("ai_request_status", "review_status", "apply_status"):
        task.pop(lifecycle_key, None)

    return {
        "task": task,
        "raw_input": packet["raw_input"],
        "program_resolver": packet["program_resolver"],
        "review_item": packet["review_item"],
        "analysis_queue_item": packet["analysis_queue_item"],
        "initial_result": packet["initial_result"],
        "candidates": packet["candidates"],
        "allowed_actions": packet["allowed_actions"],
    }


def stored_packet_input_snapshot(row: XResolutionTask) -> dict[str, Any] | None:
    if (
        row.input_snapshot_schema_version != X_RESOLUTION_INPUT_SNAPSHOT_SCHEMA_VERSION
        or not row.input_snapshot_json
    ):
        return None
    return json.loads(row.input_snapshot_json)


def packet_json(packet: dict[str, Any]) -> str:
    return json.dumps(packet, ensure_ascii=False, sort_keys=True, default=str)


def packet_hash(packet: dict[str, Any]) -> str:
    encoded = packet_json(packet).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
