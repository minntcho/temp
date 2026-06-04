from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from database.models import SyntheticImportBatch
from services.synthetic_seed_importer import import_synthetic_seed_artifacts
from tools.synthetic_data.hash_utils import sha256_file
from tools.synthetic_data.manifest_validator import resolve_bundle_path, validate_manifest_bundle

REQUIRED_DB_SEED_ARTIFACTS = {
    "activity_data",
    "companies",
    "products",
    "sites",
    "submissions",
    "validation_logs",
}


@dataclass(frozen=True)
class SyntheticArtifactImportResult:
    bundle_id: str
    run_dir: Path
    manifest_hash: str
    import_policy: str
    import_status: str
    imported_at: datetime
    record_counts: dict[str, int]
    validated_artifact_count: int
    error_summary: str | None = None

    @property
    def audit_record(self) -> dict[str, Any]:
        return {
            "bundle_id": self.bundle_id,
            "manifest_hash": self.manifest_hash,
            "import_policy": self.import_policy,
            "import_status": self.import_status,
            "imported_at": self.imported_at.isoformat(),
            "row_counts": self.record_counts,
            "error_summary": self.error_summary,
        }


def import_synthetic_artifact_bundle(db: Session, run_dir: Path | str) -> SyntheticArtifactImportResult:
    resolved_run_dir = Path(run_dir)
    try:
        validation = validate_manifest_bundle(resolved_run_dir)
        manifest = load_manifest(resolved_run_dir)
        artifact_paths = resolve_db_seed_artifact_paths(manifest=manifest, run_dir=resolved_run_dir)

        seed_result = import_synthetic_seed_artifacts(db, resolved_run_dir, artifact_paths)
        imported_at = datetime.utcnow()
        result = SyntheticArtifactImportResult(
            bundle_id=validation.bundle_id,
            run_dir=resolved_run_dir,
            manifest_hash=sha256_file(resolved_run_dir / "manifest.json"),
            import_policy=str(manifest["import_policy"]),
            import_status="IMPORTED",
            imported_at=imported_at,
            record_counts=seed_result.record_counts,
            validated_artifact_count=validation.artifact_count,
        )
        upsert_import_audit(db=db, result=result)
        db.commit()
        return result
    except Exception as exc:
        try:
            record_import_failure(db=db, run_dir=resolved_run_dir, error=exc)
        except Exception:
            db.rollback()
        raise


def load_manifest(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))


def require_db_seed_artifacts(manifest: dict[str, Any]) -> None:
    artifact_ids = set(db_seed_artifacts_by_id(manifest))
    missing = sorted(REQUIRED_DB_SEED_ARTIFACTS - artifact_ids)
    if missing:
        raise ValueError(f"missing required db_seed artifacts: {', '.join(missing)}")


def resolve_db_seed_artifact_paths(*, manifest: dict[str, Any], run_dir: Path | str) -> dict[str, Path]:
    artifacts_by_id = db_seed_artifacts_by_id(manifest)
    missing = sorted(REQUIRED_DB_SEED_ARTIFACTS - set(artifacts_by_id))
    if missing:
        raise ValueError(f"missing required db_seed artifacts: {', '.join(missing)}")

    bundle_root = Path(run_dir)
    paths: dict[str, Path] = {}
    for artifact_id in sorted(REQUIRED_DB_SEED_ARTIFACTS):
        artifact = artifacts_by_id[artifact_id]
        if artifact.get("format") != "jsonl":
            raise ValueError(f"db_seed artifact must be jsonl: {artifact_id}")
        path_value = artifact.get("path")
        if not isinstance(path_value, str) or not path_value:
            raise ValueError(f"db_seed artifact missing path: {artifact_id}")
        paths[artifact_id] = resolve_bundle_path(bundle_root=bundle_root, path=path_value)
    return paths


def db_seed_artifacts_by_id(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(artifact.get("artifact_id")): artifact
        for artifact in manifest.get("artifacts", [])
        if isinstance(artifact, dict) and artifact.get("role") == "db_seed"
    }


def upsert_import_audit(*, db: Session, result: SyntheticArtifactImportResult) -> None:
    audit = db.get(SyntheticImportBatch, result.bundle_id)
    if audit is None:
        audit = SyntheticImportBatch(bundle_id=result.bundle_id)
    audit.manifest_hash = result.manifest_hash
    audit.import_policy = result.import_policy
    audit.import_status = result.import_status
    audit.imported_at = result.imported_at
    audit.row_counts = result.record_counts
    audit.error_summary = result.error_summary
    db.merge(audit)


def record_import_failure(*, db: Session, run_dir: Path, error: Exception) -> None:
    manifest = load_manifest(run_dir)
    failure = SyntheticArtifactImportResult(
        bundle_id=str(manifest["bundle_id"]),
        run_dir=run_dir,
        manifest_hash=sha256_file(run_dir / "manifest.json"),
        import_policy=str(manifest.get("import_policy") or "unknown"),
        import_status="FAILED",
        imported_at=datetime.utcnow(),
        record_counts={},
        validated_artifact_count=0,
        error_summary=str(error),
    )
    db.rollback()
    upsert_import_audit(db=db, result=failure)
    db.commit()
