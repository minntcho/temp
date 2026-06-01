from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .hash_utils import sha256_file
from .jsonl_io import count_jsonl_rows


@dataclass(frozen=True)
class ArtifactEntry:
    artifact_id: str
    schema_version: str
    path: str
    format: str
    role: str
    row_count: int | None
    sha256: str
    import_target: str | None = None
    depends_on: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def from_file(
        cls,
        *,
        artifact_id: str,
        schema_version: str,
        bundle_root: Path | str,
        path: Path | str,
        role: str,
        import_target: str | None = None,
        depends_on: Iterable[str] = (),
        format: str | None = None,
    ) -> ArtifactEntry:
        root = Path(bundle_root).resolve()
        resolved_path = Path(path).resolve()
        try:
            relative_path = resolved_path.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"artifact path must be inside bundle root: {resolved_path}") from exc

        artifact_format = (format or resolved_path.suffix.removeprefix(".")).lower()
        return cls(
            artifact_id=artifact_id,
            schema_version=schema_version,
            path=relative_path.as_posix(),
            format=artifact_format,
            role=role,
            row_count=count_rows(resolved_path, artifact_format),
            sha256=sha256_file(resolved_path),
            import_target=import_target,
            depends_on=tuple(depends_on),
        )

    def to_dict(self) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "artifact_id": self.artifact_id,
            "schema_version": self.schema_version,
            "path": self.path,
            "format": self.format,
            "role": self.role,
            "row_count": self.row_count,
            "sha256": self.sha256,
        }
        if self.import_target is not None:
            entry["import_target"] = self.import_target
        if self.depends_on:
            entry["depends_on"] = list(self.depends_on)
        return entry


@dataclass(frozen=True)
class ExportEntry:
    export_id: str
    source_artifact_id: str
    path: str
    format: str
    row_count: int | None
    sha256: str

    @classmethod
    def from_file(
        cls,
        *,
        export_id: str,
        source_artifact_id: str,
        bundle_root: Path | str,
        path: Path | str,
        format: str | None = None,
    ) -> ExportEntry:
        root = Path(bundle_root).resolve()
        resolved_path = Path(path).resolve()
        try:
            relative_path = resolved_path.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"export path must be inside bundle root: {resolved_path}") from exc

        export_format = (format or resolved_path.suffix.removeprefix(".")).lower()
        return cls(
            export_id=export_id,
            source_artifact_id=source_artifact_id,
            path=relative_path.as_posix(),
            format=export_format,
            row_count=count_rows(resolved_path, export_format),
            sha256=sha256_file(resolved_path),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "export_id": self.export_id,
            "source_artifact_id": self.source_artifact_id,
            "path": self.path,
            "format": self.format,
            "row_count": self.row_count,
            "sha256": self.sha256,
        }


def build_manifest(
    *,
    bundle_id: str,
    generator: str,
    generator_version: str,
    created_at: str,
    profile: dict[str, Any],
    import_policy: str,
    artifacts: Iterable[ArtifactEntry],
    exports: Iterable[ExportEntry] = (),
    manifest_version: str = "1.0",
) -> dict[str, Any]:
    manifest: dict[str, Any] = {
        "manifest_version": manifest_version,
        "bundle_id": bundle_id,
        "generator": generator,
        "generator_version": generator_version,
        "created_at": created_at,
        "profile": profile,
        "import_policy": import_policy,
        "artifacts": [artifact.to_dict() for artifact in artifacts],
    }
    export_entries = [export.to_dict() for export in exports]
    if export_entries:
        manifest["exports"] = export_entries
    return manifest


def write_manifest(path: Path | str, manifest: dict[str, Any]) -> str:
    resolved_path = Path(path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2)
    resolved_path.write_text(f"{body}\n", encoding="utf-8", newline="\n")
    return sha256_file(resolved_path)


def count_rows(path: Path, artifact_format: str) -> int | None:
    if artifact_format == "jsonl":
        return count_jsonl_rows(path)
    if artifact_format == "csv":
        with path.open(encoding="utf-8", newline="") as f:
            return sum(1 for _ in csv.DictReader(f))
    return None
