from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from database.models import (
    ActivityData,
    AnalysisReviewQueueItem,
    AnalysisRun,
    InitialAnalysisResult,
    Submission,
    SubmissionAnalysisQueueLink,
)
from tools.synthetic_data.jsonl_io import read_jsonl
from tools.synthetic_data.manifest_validator import validate_manifest_bundle

REVIEW_CONTEXT_ARTIFACT_ID = "submission_analysis_queue_links"
REVIEW_CONTEXT_ROLE = "review_context"
REVIEW_CONTEXT_IMPORT_TARGET = "submission_analysis_queue_links"

SUPPORTED_ACTIVITY_FIELD_COLUMNS = {
    "raw_input",
    "normalized_material",
    "raw_input_data",
    "total_power",
    "total_lng",
    "allocated_ratio",
}


@dataclass(frozen=True)
class ReviewContextArtifactImportResult:
    bundle_id: str
    run_dir: Path
    record_counts: dict[str, int]
    validated_artifact_count: int


@dataclass(frozen=True)
class ReviewContextLinkRow:
    sub_id: int
    act_id: int
    synthetic_bundle_id: str
    analysis_run_id: str
    initial_result_id: str
    queue_item_id: str
    field_path: str
    source: str
    created_at: str


def import_review_context_artifact_bundle(
    db: Session,
    run_dir: Path | str,
) -> ReviewContextArtifactImportResult:
    resolved_run_dir = Path(run_dir)
    try:
        validation = validate_manifest_bundle(resolved_run_dir)
        manifest = load_manifest(resolved_run_dir)
        artifact = require_review_context_artifact(manifest)
        rows = read_artifact_jsonl(resolved_run_dir, artifact)
        validated_rows = [
            validate_link_row(db=db, row=row, bundle_id=validation.bundle_id, row_number=index)
            for index, row in enumerate(rows, start=1)
        ]

        for row in validated_rows:
            upsert_link_row(db=db, row=row)
        db.commit()
        return ReviewContextArtifactImportResult(
            bundle_id=validation.bundle_id,
            run_dir=resolved_run_dir,
            record_counts={REVIEW_CONTEXT_IMPORT_TARGET: len(validated_rows)},
            validated_artifact_count=validation.artifact_count,
        )
    except Exception:
        db.rollback()
        raise


def load_manifest(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))


def require_review_context_artifact(manifest: dict[str, Any]) -> dict[str, Any]:
    artifacts = [
        artifact
        for artifact in manifest.get("artifacts", [])
        if artifact.get("artifact_id") == REVIEW_CONTEXT_ARTIFACT_ID
        and artifact.get("role") == REVIEW_CONTEXT_ROLE
    ]
    if not artifacts:
        raise ValueError(f"missing required review_context artifact: {REVIEW_CONTEXT_ARTIFACT_ID}")
    artifact = artifacts[0]
    if artifact.get("format") != "jsonl":
        raise ValueError(f"review_context artifact must be jsonl: {REVIEW_CONTEXT_ARTIFACT_ID}")
    if artifact.get("import_target") != REVIEW_CONTEXT_IMPORT_TARGET:
        raise ValueError(
            f"review_context artifact import_target must be {REVIEW_CONTEXT_IMPORT_TARGET}: "
            f"{artifact.get('import_target')}"
        )
    return artifact


def read_artifact_jsonl(run_dir: Path, artifact: dict[str, Any]) -> list[dict[str, Any]]:
    return read_jsonl(run_dir / str(artifact["path"]))


def validate_link_row(
    *,
    db: Session,
    row: dict[str, Any],
    bundle_id: str,
    row_number: int,
) -> ReviewContextLinkRow:
    parsed = ReviewContextLinkRow(
        sub_id=require_int(row, "sub_id", row_number=row_number),
        act_id=require_int(row, "act_id", row_number=row_number),
        synthetic_bundle_id=require_str(row, "synthetic_bundle_id", row_number=row_number),
        analysis_run_id=require_str(row, "analysis_run_id", row_number=row_number),
        initial_result_id=require_str(row, "initial_result_id", row_number=row_number),
        queue_item_id=require_str(row, "queue_item_id", row_number=row_number),
        field_path=require_str(row, "field_path", row_number=row_number),
        source=require_str(row, "source", row_number=row_number),
        created_at=require_str(row, "created_at", row_number=row_number),
    )

    if parsed.synthetic_bundle_id != bundle_id:
        raise ValueError(
            f"row {row_number}: synthetic_bundle_id mismatch: "
            f"expected {bundle_id}, got {parsed.synthetic_bundle_id}"
        )

    submission = db.get(Submission, parsed.sub_id)
    if submission is None:
        raise ValueError(f"row {row_number}: sub_id not found: {parsed.sub_id}")
    if submission.synthetic_bundle_id != bundle_id:
        raise ValueError(
            f"row {row_number}: sub_id {parsed.sub_id} does not belong to bundle {bundle_id}"
        )

    activity = db.get(ActivityData, parsed.act_id)
    if activity is None:
        raise ValueError(f"row {row_number}: act_id not found: {parsed.act_id}")
    if activity.sub_id != parsed.sub_id:
        raise ValueError(
            f"row {row_number}: act_id {parsed.act_id} belongs to sub_id {activity.sub_id}, "
            f"not {parsed.sub_id}"
        )
    if activity.synthetic_bundle_id != bundle_id:
        raise ValueError(
            f"row {row_number}: act_id {parsed.act_id} does not belong to bundle {bundle_id}"
        )

    validate_field_path(row=parsed, activity=activity, row_number=row_number)
    require_analysis_run(
        db=db,
        bundle_id=bundle_id,
        analysis_run_id=parsed.analysis_run_id,
        row_number=row_number,
    )
    require_initial_result(
        db=db,
        bundle_id=bundle_id,
        analysis_run_id=parsed.analysis_run_id,
        initial_result_id=parsed.initial_result_id,
        row_number=row_number,
    )
    require_review_queue_item(
        db=db,
        bundle_id=bundle_id,
        analysis_run_id=parsed.analysis_run_id,
        initial_result_id=parsed.initial_result_id,
        queue_item_id=parsed.queue_item_id,
        row_number=row_number,
    )
    return parsed


def validate_field_path(
    *,
    row: ReviewContextLinkRow,
    activity: ActivityData,
    row_number: int,
) -> None:
    prefix = "activity_data."
    if not row.field_path.startswith(prefix):
        raise ValueError(f"row {row_number}: field_path must start with activity_data.: {row.field_path}")
    column_name = row.field_path.removeprefix(prefix)
    if column_name not in SUPPORTED_ACTIVITY_FIELD_COLUMNS:
        raise ValueError(f"row {row_number}: unsupported activity_data field: {row.field_path}")
    if getattr(activity, column_name) is None:
        raise ValueError(
            f"row {row_number}: field_path {row.field_path} points at a null activity value "
            f"for act_id {row.act_id}"
        )


def require_analysis_run(
    *,
    db: Session,
    bundle_id: str,
    analysis_run_id: str,
    row_number: int,
) -> None:
    if db.get(AnalysisRun, {"synthetic_bundle_id": bundle_id, "analysis_run_id": analysis_run_id}) is None:
        raise ValueError(f"row {row_number}: analysis_run_id not found in bundle {bundle_id}: {analysis_run_id}")


def require_initial_result(
    *,
    db: Session,
    bundle_id: str,
    analysis_run_id: str,
    initial_result_id: str,
    row_number: int,
) -> None:
    initial_result = db.get(
        InitialAnalysisResult,
        {"synthetic_bundle_id": bundle_id, "initial_result_id": initial_result_id},
    )
    if initial_result is None:
        raise ValueError(f"row {row_number}: initial_result_id not found in bundle {bundle_id}: {initial_result_id}")
    if initial_result.analysis_run_id != analysis_run_id:
        raise ValueError(
            f"row {row_number}: initial_result_id {initial_result_id} belongs to "
            f"analysis_run_id {initial_result.analysis_run_id}, not {analysis_run_id}"
        )


def require_review_queue_item(
    *,
    db: Session,
    bundle_id: str,
    analysis_run_id: str,
    initial_result_id: str,
    queue_item_id: str,
    row_number: int,
) -> None:
    queue_item = db.get(
        AnalysisReviewQueueItem,
        {"synthetic_bundle_id": bundle_id, "queue_item_id": queue_item_id},
    )
    if queue_item is None:
        raise ValueError(f"row {row_number}: queue_item_id not found in bundle {bundle_id}: {queue_item_id}")
    if queue_item.analysis_run_id != analysis_run_id:
        raise ValueError(
            f"row {row_number}: queue_item_id {queue_item_id} belongs to "
            f"analysis_run_id {queue_item.analysis_run_id}, not {analysis_run_id}"
        )
    if queue_item.initial_result_id != initial_result_id:
        raise ValueError(
            f"row {row_number}: queue_item_id {queue_item_id} points at "
            f"initial_result_id {queue_item.initial_result_id}, not {initial_result_id}"
        )


def upsert_link_row(*, db: Session, row: ReviewContextLinkRow) -> None:
    existing = (
        db.query(SubmissionAnalysisQueueLink)
        .filter(
            SubmissionAnalysisQueueLink.sub_id == row.sub_id,
            SubmissionAnalysisQueueLink.synthetic_bundle_id == row.synthetic_bundle_id,
            SubmissionAnalysisQueueLink.analysis_run_id == row.analysis_run_id,
            SubmissionAnalysisQueueLink.queue_item_id == row.queue_item_id,
        )
        .one_or_none()
    )
    if existing is None:
        db.add(
            SubmissionAnalysisQueueLink(
                sub_id=row.sub_id,
                act_id=row.act_id,
                synthetic_bundle_id=row.synthetic_bundle_id,
                analysis_run_id=row.analysis_run_id,
                initial_result_id=row.initial_result_id,
                queue_item_id=row.queue_item_id,
                field_path=row.field_path,
                source=row.source,
                created_at=row.created_at,
            )
        )
        return

    existing.act_id = row.act_id
    existing.initial_result_id = row.initial_result_id
    existing.field_path = row.field_path
    existing.source = row.source
    existing.created_at = row.created_at


def require_int(row: dict[str, Any], field_name: str, *, row_number: int) -> int:
    value = row.get(field_name)
    if value is None or value == "":
        raise ValueError(f"row {row_number}: missing required field: {field_name}")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"row {row_number}: {field_name} must be an integer: {value!r}") from exc


def require_str(row: dict[str, Any], field_name: str, *, row_number: int) -> str:
    value = row.get(field_name)
    if value is None:
        raise ValueError(f"row {row_number}: missing required field: {field_name}")
    text = str(value).strip()
    if not text:
        raise ValueError(f"row {row_number}: missing required field: {field_name}")
    return text
