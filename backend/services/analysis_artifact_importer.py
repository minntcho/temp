from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from database.models import (
    AnalysisAppliedResult,
    AnalysisReviewEvent,
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
)
from tools.synthetic_data.jsonl_io import read_jsonl
from tools.synthetic_data.manifest_validator import validate_manifest_bundle

REQUIRED_ANALYSIS_ARTIFACTS = {
    "analysis_runs",
    "initial_analysis_results",
    "review_queue_items",
}
OPTIONAL_ANALYSIS_ARTIFACTS = {
    "review_events",
    "applied_results",
}


@dataclass(frozen=True)
class AnalysisArtifactImportResult:
    bundle_id: str
    run_dir: Path
    record_counts: dict[str, int]
    validated_artifact_count: int


def import_analysis_artifact_bundle(db: Session, run_dir: Path | str) -> AnalysisArtifactImportResult:
    resolved_run_dir = Path(run_dir)
    validation = validate_manifest_bundle(resolved_run_dir)
    manifest = load_manifest(resolved_run_dir)
    artifacts_by_id = require_analysis_artifacts(manifest)
    bundle_id = validation.bundle_id

    analysis_run_rows = read_artifact_jsonl(resolved_run_dir, artifacts_by_id["analysis_runs"])
    initial_result_rows = read_artifact_jsonl(resolved_run_dir, artifacts_by_id["initial_analysis_results"])
    review_queue_rows = read_artifact_jsonl(resolved_run_dir, artifacts_by_id["review_queue_items"])
    review_event_rows = read_optional_artifact_jsonl(resolved_run_dir, artifacts_by_id.get("review_events"))
    applied_result_rows = read_optional_artifact_jsonl(resolved_run_dir, artifacts_by_id.get("applied_results"))

    for row in analysis_run_rows:
        db.merge(build_analysis_run(row=row, bundle_id=bundle_id))
    db.flush()
    for row in initial_result_rows:
        db.merge(build_initial_result(row=row, bundle_id=bundle_id))
    db.flush()
    for row in review_queue_rows:
        db.merge(build_review_queue_item(row=row, bundle_id=bundle_id))
    db.flush()
    for row in review_event_rows:
        require_analysis_run(db=db, bundle_id=bundle_id, analysis_run_id=str(row["analysis_run_id"]))
        require_review_queue_item(db=db, bundle_id=bundle_id, queue_item_id=str(row["queue_item_id"]))
        db.merge(build_review_event(row=row, bundle_id=bundle_id))
    db.flush()
    for row in applied_result_rows:
        require_analysis_run(db=db, bundle_id=bundle_id, analysis_run_id=str(row["analysis_run_id"]))
        require_review_queue_item(db=db, bundle_id=bundle_id, queue_item_id=str(row["queue_item_id"]))
        require_initial_result(db=db, bundle_id=bundle_id, initial_result_id=str(row["initial_result_id"]))
        db.merge(build_applied_result(row=row, bundle_id=bundle_id))
    db.commit()

    record_counts = {
        "analysis_runs": len(analysis_run_rows),
        "initial_analysis_results": len(initial_result_rows),
        "review_queue_items": len(review_queue_rows),
    }
    if "review_events" in artifacts_by_id:
        record_counts["review_events"] = len(review_event_rows)
    if "applied_results" in artifacts_by_id:
        record_counts["applied_results"] = len(applied_result_rows)

    return AnalysisArtifactImportResult(
        bundle_id=bundle_id,
        run_dir=resolved_run_dir,
        record_counts=record_counts,
        validated_artifact_count=validation.artifact_count,
    )


def load_manifest(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))


def require_analysis_artifacts(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    artifacts_by_id = {
        artifact.get("artifact_id"): artifact
        for artifact in manifest.get("artifacts", [])
        if artifact.get("role") == "analysis"
    }
    missing = sorted(REQUIRED_ANALYSIS_ARTIFACTS - set(artifacts_by_id))
    if missing:
        raise ValueError(f"missing required analysis artifacts: {', '.join(missing)}")
    selected_artifact_ids = sorted(REQUIRED_ANALYSIS_ARTIFACTS | (OPTIONAL_ANALYSIS_ARTIFACTS & set(artifacts_by_id)))
    return {
        artifact_id: artifacts_by_id[artifact_id]
        for artifact_id in selected_artifact_ids
    }


def read_artifact_jsonl(run_dir: Path, artifact: dict[str, Any]) -> list[dict[str, Any]]:
    if artifact.get("format") != "jsonl":
        raise ValueError(f"analysis artifact must be jsonl: {artifact.get('artifact_id')}")
    return read_jsonl(run_dir / str(artifact["path"]))


def read_optional_artifact_jsonl(run_dir: Path, artifact: dict[str, Any] | None) -> list[dict[str, Any]]:
    if artifact is None:
        return []
    return read_artifact_jsonl(run_dir, artifact)


def build_analysis_run(*, row: dict[str, Any], bundle_id: str) -> AnalysisRun:
    return AnalysisRun(
        synthetic_bundle_id=bundle_id,
        analysis_run_id=str(row["analysis_run_id"]),
        artifact_run_id=str(row["artifact_run_id"]),
        profile_name=str(row["profile_name"]),
        input_source=str(row["input_source"]),
        started_at=str(row["started_at"]),
        finished_at=str(row["finished_at"]),
        status=str(row["status"]),
    )


def build_initial_result(*, row: dict[str, Any], bundle_id: str) -> InitialAnalysisResult:
    return InitialAnalysisResult(
        synthetic_bundle_id=bundle_id,
        initial_result_id=str(row["initial_result_id"]),
        analysis_run_id=str(row["analysis_run_id"]),
        target_type=str(row["target_type"]),
        target_id=str(row["target_id"]),
        raw_value=none_if_missing(row.get("raw_value")),
        normalized_value=none_if_missing(row.get("normalized_value")),
        metric=str(row["metric"]),
        auto_status=str(row["auto_status"]),
        score=float_or_none(row.get("score")),
        severity=str(row["severity"]),
        reason_code=str(row["reason_code"]),
        proxy_used=bool(row.get("proxy_used")),
        proxy_value=none_if_missing(row.get("proxy_value")),
        proxy_reason=none_if_missing(row.get("proxy_reason")),
        created_at=str(row["created_at"]),
    )


def build_review_queue_item(*, row: dict[str, Any], bundle_id: str) -> AnalysisReviewQueueItem:
    return AnalysisReviewQueueItem(
        synthetic_bundle_id=bundle_id,
        queue_item_id=str(row["queue_item_id"]),
        analysis_run_id=str(row["analysis_run_id"]),
        initial_result_id=str(row["initial_result_id"]),
        target_type=str(row["target_type"]),
        target_id=str(row["target_id"]),
        item_type=str(row["item_type"]),
        auto_status=str(row["auto_status"]),
        review_status=str(row["review_status"]),
        resolution_status=str(row["resolution_status"]),
        assigned_to=none_if_missing(row.get("assigned_to")),
        created_at=str(row["created_at"]),
    )


def build_review_event(*, row: dict[str, Any], bundle_id: str) -> AnalysisReviewEvent:
    return AnalysisReviewEvent(
        synthetic_bundle_id=bundle_id,
        review_event_id=str(row["review_event_id"]),
        analysis_run_id=str(row["analysis_run_id"]),
        queue_item_id=str(row["queue_item_id"]),
        reviewer_id=str(row["reviewer_id"]),
        action=str(row["action"]),
        review_status=str(row["review_status"]),
        resolution_status=str(row["resolution_status"]),
        review_reason=none_if_missing(row.get("review_reason")),
        comment=none_if_missing(row.get("comment")),
        created_at=str(row["created_at"]),
    )


def build_applied_result(*, row: dict[str, Any], bundle_id: str) -> AnalysisAppliedResult:
    return AnalysisAppliedResult(
        synthetic_bundle_id=bundle_id,
        applied_id=str(row["applied_id"]),
        review_event_id=none_if_missing(row.get("review_event_id")),
        analysis_run_id=str(row["analysis_run_id"]),
        queue_item_id=str(row["queue_item_id"]),
        initial_result_id=str(row["initial_result_id"]),
        applied_value=none_if_missing(row.get("applied_value")),
        applied_unit=none_if_missing(row.get("applied_unit")),
        applied_policy=str(row["applied_policy"]),
        applied_by=str(row["applied_by"]),
        applied_at=str(row["applied_at"]),
    )


def require_analysis_run(*, db: Session, bundle_id: str, analysis_run_id: str) -> None:
    if db.get(AnalysisRun, {"synthetic_bundle_id": bundle_id, "analysis_run_id": analysis_run_id}) is None:
        raise ValueError(f"analysis_run_id not found in bundle {bundle_id}: {analysis_run_id}")


def require_initial_result(*, db: Session, bundle_id: str, initial_result_id: str) -> None:
    if db.get(
        InitialAnalysisResult,
        {"synthetic_bundle_id": bundle_id, "initial_result_id": initial_result_id},
    ) is None:
        raise ValueError(f"initial_result_id not found in bundle {bundle_id}: {initial_result_id}")


def require_review_queue_item(*, db: Session, bundle_id: str, queue_item_id: str) -> None:
    if db.get(
        AnalysisReviewQueueItem,
        {"synthetic_bundle_id": bundle_id, "queue_item_id": queue_item_id},
    ) is None:
        raise ValueError(f"queue_item_id not found in bundle {bundle_id}: {queue_item_id}")


def none_if_missing(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text else None


def float_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)
