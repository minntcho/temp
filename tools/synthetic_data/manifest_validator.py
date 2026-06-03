from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .artifact_manifest import count_rows
from .hash_utils import sha256_file

SUPPORTED_MANIFEST_VERSIONS = {"1.0"}
SUPPORTED_ARTIFACT_SCHEMAS: dict[str, set[str]] = {
    "activity_data": {"1.0"},
    "analysis_runs": {"1.0"},
    "anomaly_candidates": {"1.0"},
    "anomaly_events": {"1.0"},
    "applied_results": {"1.0"},
    "baseline_confidence": {"1.0"},
    "companies": {"1.0"},
    "company_profiles": {"1.0"},
    "expected_effects": {"1.0"},
    "initial_analysis_results": {"1.0"},
    "injection_batches": {"1.0"},
    "monthly_baseline": {"1.0"},
    "monthly_observed": {"1.0"},
    "products": {"1.0"},
    "review_queue_items": {"1.0"},
    "review_events": {"1.0"},
    "review_seed_cases": {"1.0"},
    "sites": {"1.0"},
    "source_to_observation_map": {"1.0"},
    "source_to_seed_map": {"1.0"},
    "source_trace": {"1.0"},
    "submission_analysis_queue_links": {"1.0"},
    "submissions": {"1.0"},
    "submitted_rows": {"1.0"},
    "validation_logs": {"1.0"},
}
SUPPORTED_FORMATS = {"csv", "json", "jsonl"}


@dataclass(frozen=True)
class ManifestValidationResult:
    bundle_id: str
    artifact_count: int
    export_count: int


class ManifestValidationError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


def validate_manifest_bundle(run_dir: Path | str) -> ManifestValidationResult:
    bundle_root = Path(run_dir)
    manifest = load_manifest(bundle_root)
    errors: list[str] = []

    if manifest.get("manifest_version") not in SUPPORTED_MANIFEST_VERSIONS:
        errors.append(f"unsupported manifest_version: {manifest.get('manifest_version')!r}")
    if not manifest.get("bundle_id"):
        errors.append("missing bundle_id")
    if manifest.get("import_policy") != "replace_bundle":
        errors.append(f"unsupported import_policy: {manifest.get('import_policy')!r}")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list):
        errors.append("artifacts must be a list")
        artifacts = []

    seen_artifact_ids: set[str] = set()
    for index, artifact in enumerate(artifacts):
        if not isinstance(artifact, dict):
            errors.append(f"artifacts[{index}] must be an object")
            continue
        artifact_id = str(artifact.get("artifact_id", ""))
        if artifact_id in seen_artifact_ids:
            errors.append(f"duplicate artifact_id: {artifact_id}")
        seen_artifact_ids.add(artifact_id)
        validate_artifact_entry(
            bundle_root=bundle_root,
            entry=artifact,
            index=index,
            errors=errors,
        )

    exports = manifest.get("exports", [])
    if exports is None:
        exports = []
    if not isinstance(exports, list):
        errors.append("exports must be a list")
        exports = []
    for index, export in enumerate(exports):
        if not isinstance(export, dict):
            errors.append(f"exports[{index}] must be an object")
            continue
        source_artifact_id = export.get("source_artifact_id")
        if source_artifact_id not in seen_artifact_ids:
            errors.append(f"exports[{index}] unknown source_artifact_id: {source_artifact_id!r}")
        validate_file_entry(bundle_root=bundle_root, entry=export, label=f"exports[{index}]", errors=errors)

    if errors:
        raise ManifestValidationError(errors)

    return ManifestValidationResult(
        bundle_id=str(manifest["bundle_id"]),
        artifact_count=len(artifacts),
        export_count=len(exports),
    )


def load_manifest(bundle_root: Path) -> dict[str, Any]:
    manifest_path = bundle_root / "manifest.json"
    if not manifest_path.exists():
        raise ManifestValidationError([f"missing manifest.json: {manifest_path}"])
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ManifestValidationError(["manifest.json must contain a JSON object"])
    return manifest


def validate_artifact_entry(
    *,
    bundle_root: Path,
    entry: dict[str, Any],
    index: int,
    errors: list[str],
) -> None:
    label = f"artifacts[{index}]"
    artifact_id = entry.get("artifact_id")
    if artifact_id not in SUPPORTED_ARTIFACT_SCHEMAS:
        errors.append(f"{label} unsupported artifact_id: {artifact_id!r}")
    elif entry.get("schema_version") not in SUPPORTED_ARTIFACT_SCHEMAS[str(artifact_id)]:
        errors.append(
            f"{label} unsupported schema_version for {artifact_id}: {entry.get('schema_version')!r}"
        )
    validate_file_entry(bundle_root=bundle_root, entry=entry, label=label, errors=errors)


def validate_file_entry(
    *,
    bundle_root: Path,
    entry: dict[str, Any],
    label: str,
    errors: list[str],
) -> None:
    artifact_format = entry.get("format")
    if artifact_format not in SUPPORTED_FORMATS:
        errors.append(f"{label} unsupported format: {artifact_format!r}")
        return

    path_value = entry.get("path")
    if not isinstance(path_value, str) or not path_value:
        errors.append(f"{label} missing path")
        return

    try:
        path = resolve_bundle_path(bundle_root=bundle_root, path=path_value)
    except ValueError as exc:
        errors.append(f"{label} {exc}")
        return

    if not path.exists():
        errors.append(f"{label} missing file: {path_value}")
        return

    expected_sha = entry.get("sha256")
    actual_sha = sha256_file(path)
    if expected_sha != actual_sha:
        errors.append(f"{label} sha256 mismatch: {path_value}")

    expected_row_count = entry.get("row_count")
    actual_row_count = count_rows(path, str(artifact_format))
    if expected_row_count != actual_row_count:
        errors.append(
            f"{label} row_count mismatch for {path_value}: expected {expected_row_count!r}, got {actual_row_count!r}"
        )


def resolve_bundle_path(*, bundle_root: Path, path: str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        raise ValueError(f"path must be bundle-relative: {path}")
    resolved_root = bundle_root.resolve()
    resolved_path = (resolved_root / candidate).resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(f"path escapes bundle root: {path}") from exc
    return resolved_path
