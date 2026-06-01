from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.synthetic_data.artifact_manifest import ArtifactEntry, ExportEntry, build_manifest, write_manifest
from tools.synthetic_data.hash_utils import sha256_file
from tools.synthetic_data.jsonl_io import read_jsonl, write_jsonl


class ArtifactIoTest(unittest.TestCase):
    def test_write_jsonl_uses_canonical_encoding_and_hashes_written_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "artifacts" / "rows.jsonl"
            rows = [
                {"b": 2, "a": "한글", "missing": None},
                {"nested": {"z": 1, "a": [2, 1]}},
            ]

            stats = write_jsonl(path, rows)

            self.assertEqual(
                path.read_text(encoding="utf-8"),
                '{"a":"한글","b":2,"missing":null}\n{"nested":{"a":[2,1],"z":1}}\n',
            )
            self.assertEqual(stats.row_count, 2)
            self.assertEqual(stats.sha256, sha256_file(path))
            self.assertEqual(read_jsonl(path), rows)

    def test_read_jsonl_rejects_blank_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "bad.jsonl"
            path.write_text('{"a":1}\n\n', encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "blank line"):
                read_jsonl(path)

    def test_manifest_entries_use_bundle_relative_paths_and_artifact_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bundle_root = Path(tmpdir) / "bundle"
            artifact_path = bundle_root / "artifacts" / "db_seed" / "submissions.jsonl"
            artifact_stats = write_jsonl(artifact_path, [{"sub_id": 9001, "workflow_status": "SUBMITTED"}])

            entry = ArtifactEntry.from_file(
                artifact_id="submissions",
                schema_version="1.0",
                bundle_root=bundle_root,
                path=artifact_path,
                role="db_seed",
                import_target="submissions",
                depends_on=["companies", "sites", "products"],
            )
            manifest = build_manifest(
                bundle_id="synthetic-run-001",
                generator="rkbuhtig_synthetic_db_seed",
                generator_version="0.1.0",
                created_at="2026-06-01T00:00:00Z",
                profile={"profile_id": "review_smoke", "schema_version": "1.0", "random_seed": 7},
                import_policy="replace_bundle",
                artifacts=[entry],
            )
            manifest_hash = write_manifest(bundle_root / "manifest.json", manifest)

            loaded = json.loads((bundle_root / "manifest.json").read_text(encoding="utf-8"))
            self.assertNotIn("manifest_hash", loaded)
            self.assertEqual(manifest_hash, sha256_file(bundle_root / "manifest.json"))
            self.assertEqual(loaded["manifest_version"], "1.0")
            self.assertEqual(loaded["bundle_id"], "synthetic-run-001")
            self.assertEqual(loaded["import_policy"], "replace_bundle")
            self.assertEqual(
                loaded["artifacts"],
                [
                    {
                        "artifact_id": "submissions",
                        "schema_version": "1.0",
                        "path": "artifacts/db_seed/submissions.jsonl",
                        "format": "jsonl",
                        "role": "db_seed",
                        "row_count": artifact_stats.row_count,
                        "sha256": artifact_stats.sha256,
                        "import_target": "submissions",
                        "depends_on": ["companies", "sites", "products"],
                    }
                ],
            )

    def test_manifest_exports_reference_canonical_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bundle_root = Path(tmpdir) / "bundle"
            export_path = bundle_root / "exports" / "db_seed" / "submissions.csv"
            export_path.parent.mkdir(parents=True, exist_ok=True)
            export_path.write_text("sub_id,workflow_status\n9001,SUBMITTED\n", encoding="utf-8", newline="\n")

            export = ExportEntry.from_file(
                export_id="submissions_csv",
                source_artifact_id="submissions",
                bundle_root=bundle_root,
                path=export_path,
            )
            manifest = build_manifest(
                bundle_id="synthetic-run-001",
                generator="rkbuhtig_synthetic_db_seed",
                generator_version="0.1.0",
                created_at="2026-06-01T00:00:00Z",
                profile={"profile_id": "review_smoke", "schema_version": "1.0", "random_seed": 7},
                import_policy="replace_bundle",
                artifacts=[],
                exports=[export],
            )

            self.assertEqual(
                manifest["exports"],
                [
                    {
                        "export_id": "submissions_csv",
                        "source_artifact_id": "submissions",
                        "path": "exports/db_seed/submissions.csv",
                        "format": "csv",
                        "row_count": 1,
                        "sha256": sha256_file(export_path),
                    }
                ],
            )


if __name__ == "__main__":
    unittest.main()
