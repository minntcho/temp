from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from database.models import ValidationLog
from services.review_runtime_context_service import ReviewRuntimeContextService, ReviewRuntimeLink


class ReviewQueueService:
    MATERIAL_ALIASES = {
        "알미늄 판넬": {
            "entity_type": "material",
            "entity_id": "MAT_ALUMINUM_SHEET",
            "canonical_name": "Aluminum Sheet",
            "matched_alias": "알미늄 판넬",
            "language_code": "ko",
            "similarity_score": 0.96,
            "exact_match": True,
        },
        "알루미늄 판넬": {
            "entity_type": "material",
            "entity_id": "MAT_ALUMINUM_SHEET",
            "canonical_name": "Aluminum Sheet",
            "matched_alias": "알루미늄 판넬",
            "language_code": "ko",
            "similarity_score": 1.0,
            "exact_match": True,
        },
        "aluminum sheet": {
            "entity_type": "material",
            "entity_id": "MAT_ALUMINUM_SHEET",
            "canonical_name": "Aluminum Sheet",
            "matched_alias": "Aluminum Sheet",
            "language_code": "en",
            "similarity_score": 1.0,
            "exact_match": True,
        },
        "铝板": {
            "entity_type": "material",
            "entity_id": "MAT_ALUMINUM_SHEET",
            "canonical_name": "Aluminum Sheet",
            "matched_alias": "铝板",
            "language_code": "zh",
            "similarity_score": 1.0,
            "exact_match": True,
        },
        "구리 바": {
            "entity_type": "material",
            "entity_id": "MAT_COPPER_BAR",
            "canonical_name": "Copper Bar",
            "matched_alias": "구리 바",
            "language_code": "ko",
            "similarity_score": 0.92,
            "exact_match": True,
        },
        "copper foil": {
            "entity_type": "material",
            "entity_id": "MAT_COPPER_FOIL",
            "canonical_name": "Copper Foil",
            "matched_alias": "Copper Foil",
            "language_code": "en",
            "similarity_score": 1.0,
            "exact_match": True,
        },
    }

    NUMERIC_OUTLIER_THRESHOLD_MWH = 10000

    @classmethod
    def build_mock_review_items(cls, payload: dict[str, Any]) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        material_item = cls._build_material_review_item(payload)
        if material_item is not None:
            items.append(material_item)

        power_item = cls._build_power_review_item(payload)
        if power_item is not None:
            items.append(power_item)

        return items

    @classmethod
    def create_review_logs(
        cls,
        db: Session,
        sub_id: int,
        payload: dict[str, Any] | None = None,
        review_items: list[dict[str, Any]] | None = None,
    ) -> list[ValidationLog]:
        if review_items is None:
            if payload is None:
                raise ValueError("payload is required when review_items are not provided")
            review_items = cls.build_mock_review_items(payload)

        logs = [cls.to_validation_log(sub_id, item) for item in review_items]
        for log in logs:
            db.add(log)
        return logs

    @classmethod
    def list_review_items(cls, db: Session) -> list[dict[str, Any]]:
        logs = db.query(ValidationLog).order_by(ValidationLog.created_at.desc()).all()
        return [cls.from_validation_log(log, db=db) for log in logs]

    @staticmethod
    def to_validation_log(sub_id: int, review_item: dict[str, Any]) -> ValidationLog:
        raw_value = str(review_item.get("raw_value", ""))
        suggestion = ReviewQueueService._short_suggestion(review_item)
        return ValidationLog(
            sub_id=sub_id,
            raw_input=raw_value[:100],
            ai_suggestion=suggestion[:100],
            rfi_template_draft=json.dumps(review_item, ensure_ascii=False, sort_keys=True),
            status="OPEN",
            synthetic_bundle_id=review_item.get("synthetic_bundle_id"),
            analysis_run_id=review_item.get("analysis_run_id"),
            queue_item_id=review_item.get("queue_item_id"),
        )

    @staticmethod
    def from_validation_log(
        log: ValidationLog,
        db: Session | None = None,
        runtime_link: ReviewRuntimeLink | None = None,
    ) -> dict[str, Any]:
        try:
            item = json.loads(log.rfi_template_draft or "{}")
        except json.JSONDecodeError:
            item = {
                "field_path": "unknown",
                "raw_value": log.raw_input,
                "engine": "legacy",
                "decision": log.status or "open",
                "candidate_json": [],
                "confidence": None,
                "ai_status": "not_run",
            }

        item["review_item_id"] = log.log_id
        item["sub_id"] = log.sub_id
        item["queue_status"] = log.status
        item["created_at"] = log.created_at.isoformat() if log.created_at else None
        item["synthetic_bundle_id"] = log.synthetic_bundle_id
        item["analysis_run_id"] = log.analysis_run_id
        item["queue_item_id"] = log.queue_item_id
        item["bridge_status"] = log.status
        item["bridge_status_source"] = "validation_log"
        if db is not None:
            if runtime_link is None:
                context = ReviewRuntimeContextService.get_legacy_review_item_context(
                    db,
                    log.log_id,
                )
                runtime_link = context.link if context else None
            if runtime_link is not None:
                item.update(ReviewQueueService._runtime_review_projection(db, runtime_link))
        return item

    @staticmethod
    def _runtime_review_projection(db: Session, link: ReviewRuntimeLink) -> dict[str, str]:
        from services.analysis_db_service import AnalysisDbReadService

        try:
            queue_item = (
                AnalysisDbReadService(db, bundle_id=link.synthetic_bundle_id)
                .get_review_queue_item(link.analysis_run_id, link.queue_item_id)
            )
        except KeyError:
            return {}

        return {
            "review_status": queue_item["review_status"],
            "resolution_status": queue_item["resolution_status"],
            "runtime_status_source": "analysis_review_event_projection",
        }

    @classmethod
    def _build_material_review_item(cls, payload: dict[str, Any]) -> dict[str, Any] | None:
        raw_value = (payload.get("rawInputMaterial") or "").strip()
        if not raw_value:
            return None

        normalized = raw_value.lower()
        candidate = cls.MATERIAL_ALIASES.get(normalized) or cls.MATERIAL_ALIASES.get(raw_value)
        evidence_files = payload.get("evidenceFiles") or payload.get("evidence_files") or []

        if candidate:
            return {
                "field_path": "activity_data.raw_input",
                "field_label": "소재명",
                "raw_value": raw_value,
                "normalized_value": raw_value,
                "engine": "sklearn",
                "decision": "mapped_candidate",
                "candidate_json": [candidate],
                "confidence": candidate["similarity_score"],
                "ai_status": "not_run",
                "admin_action": "match_existing_material",
                "rfi_template_draft": None,
                "status": "open",
            }

        if evidence_files:
            decision = "new_catalog_candidate"
            rfi_draft = None
            admin_action = "review_new_catalog_candidate"
        else:
            decision = "evidence_required"
            rfi_draft = (
                f"입력한 소재명 '{raw_value}'은 표준 소재 후보에서 확인되지 않았습니다. "
                "MSDS 또는 사양서를 증빙으로 첨부해 주세요."
            )
            admin_action = "request_evidence"

        return {
            "field_path": "activity_data.raw_input",
            "field_label": "소재명",
            "raw_value": raw_value,
            "normalized_value": raw_value,
            "engine": "sklearn",
            "decision": decision,
            "candidate_json": [],
            "confidence": 0.12,
            "ai_status": "not_run",
            "admin_action": admin_action,
            "rfi_template_draft": rfi_draft,
            "status": "open",
        }

    @classmethod
    def _build_power_review_item(cls, payload: dict[str, Any]) -> dict[str, Any] | None:
        raw_value = payload.get("totalFactoryPower")
        if raw_value is None:
            return None

        try:
            power_value = float(raw_value)
        except (TypeError, ValueError):
            return {
                "field_path": "activity_data.total_power",
                "field_label": "전력량",
                "raw_value": raw_value,
                "normalized_value": raw_value,
                "engine": "rule",
                "decision": "invalid_number",
                "candidate_json": [],
                "confidence": 1.0,
                "ai_status": "not_run",
                "admin_action": "request_correction",
                "rfi_template_draft": "전력 사용량이 숫자 형식이 아닙니다.",
                "status": "open",
            }

        if power_value <= cls.NUMERIC_OUTLIER_THRESHOLD_MWH:
            return None

        return {
            "field_path": "activity_data.total_power",
            "field_label": "전력량",
            "raw_value": raw_value,
            "normalized_value": power_value,
            "engine": "sklearn",
            "decision": "numeric_outlier",
            "candidate_json": [
                {
                    "metric": "totalFactoryPower",
                    "message": "mock baseline 대비 전력 사용량이 큽니다.",
                    "baseline": cls.NUMERIC_OUTLIER_THRESHOLD_MWH,
                    "observed": power_value,
                }
            ],
            "confidence": 0.87,
            "ai_status": "not_run",
            "admin_action": "review_numeric_outlier",
            "rfi_template_draft": None,
            "status": "open",
        }

    @staticmethod
    def _short_suggestion(review_item: dict[str, Any]) -> str:
        candidates = review_item.get("candidate_json") or []
        if candidates:
            first = candidates[0]
            return str(first.get("entity_id") or first.get("message") or review_item["decision"])
        return str(review_item["decision"])
