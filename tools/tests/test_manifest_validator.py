from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.synthetic_data.generator import generate_db_seed_run
from tools.synthetic_data.hash_utils import sha256_file
from tools.synthetic_data.injection_analysis import analyze_injection_batch
from tools.synthetic_data.injection_batches import generate_injection_batch
from tools.synthetic_data.manifest_validator import ManifestValidationError, validate_manifest_bundle


class ManifestValidatorTest(unittest.TestCase):
    def test_validates_generated_bundle_after_injection_analysis(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"
            generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")
            batch = generate_injection_batch(
                run_dir=run_dir,
                scenario_name="monthly_variation",
                period="2026-06",
                seed=42,
            )
            analyze_injection_batch(run_dir=run_dir, batch_id=batch.batch_id)

            result = validate_manifest_bundle(run_dir)
            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            artifact_ids = {artifact["artifact_id"] for artifact in manifest["artifacts"]}
            exports_by_id = {export["export_id"]: export for export in manifest["exports"]}

            self.assertEqual(result.bundle_id, "anomaly_mvp_v1_seed_1")
            self.assertEqual(result.artifact_count, 23)
            self.assertIn("submission_analysis_queue_links", artifact_ids)
            self.assertEqual(result.export_count, 19)
            self.assertEqual(exports_by_id["analysis_runs_csv"]["source_artifact_id"], "analysis_runs")
            self.assertEqual(exports_by_id["analysis_runs_csv"]["row_count"], 2)
            self.assertEqual(
                exports_by_id["analysis_runs_csv"]["sha256"],
                sha256_file(run_dir / "exports" / "analysis" / "analysis_runs.csv"),
            )

    def test_rejects_artifact_hash_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir) / "review_smoke_seed_1"
            generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="review_smoke")
            (run_dir / "artifacts" / "db_seed" / "submissions.jsonl").write_text(
                '{"sub_id":9999}\n',
                encoding="utf-8",
                newline="\n",
            )

            with self.assertRaisesRegex(ManifestValidationError, "sha256 mismatch"):
                validate_manifest_bundle(run_dir)

    def test_rejects_unsupported_artifact_schema_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir) / "review_smoke_seed_1"
            generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="review_smoke")
            manifest_path = run_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["artifacts"][0]["schema_version"] = "9.9"
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

            with self.assertRaisesRegex(ManifestValidationError, "unsupported schema_version"):
                validate_manifest_bundle(run_dir)

    def test_cli_validate_command_accepts_generated_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir) / "review_smoke_seed_1"
            generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="review_smoke")

            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.synthetic_data",
                    "validate",
                    "--run-dir",
                    str(run_dir),
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn("[OK] manifest validated:", completed.stdout)
            self.assertIn("[OK] artifacts: 7", completed.stdout)


if __name__ == "__main__":
    unittest.main()
