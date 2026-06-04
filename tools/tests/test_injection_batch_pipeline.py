from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.synthetic_data.generator import generate_db_seed_run
from tools.synthetic_data.hash_utils import sha256_file
from tools.synthetic_data.injection_batches import generate_injection_batch
from tools.synthetic_data.jsonl_io import read_jsonl
from tools.synthetic_data.schema import INJECTION_FILES


class InjectionBatchPipelineTest(unittest.TestCase):
    def test_generates_seeded_injection_batch_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"
            generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")

            result = generate_injection_batch(
                run_dir=run_dir,
                scenario_name="monthly_variation",
                period="2026-06",
                seed=42,
            )

            self.assertEqual(result.batch_id, "IB-202606-0042")
            batch_dir = run_dir / "injections" / result.batch_id
            for file_name in INJECTION_FILES:
                self.assertTrue((batch_dir / file_name).exists(), file_name)

            batch = json.loads((batch_dir / "injection_batch.json").read_text(encoding="utf-8"))
            self.assertEqual(batch["batch_id"], "IB-202606-0042")
            self.assertEqual(batch["artifact_run_id"], "anomaly_mvp_v1_seed_1")
            self.assertEqual(batch["baseline_seed_id"], "BS-anomaly_mvp_v1_seed_1")
            self.assertEqual(batch["scenario_id"], "SCN-monthly-variation")
            self.assertEqual(batch["scenario_version"], "1")
            self.assertEqual(batch["period"], "2026-06")
            self.assertEqual(batch["mode"], "seeded_random")
            self.assertEqual(batch["random_seed"], 42)
            self.assertEqual(batch["row_count"], 4)
            self.assertEqual(batch["status"], "CREATED")

            submitted_rows = read_csv(batch_dir / "submitted_rows.csv")
            self.assertEqual(len(submitted_rows), 4)
            self.assertEqual({row["batch_id"] for row in submitted_rows}, {"IB-202606-0042"})
            self.assertEqual({row["period"] for row in submitted_rows}, {"2026-06"})
            self.assertEqual(
                {row["effect_type"] for row in submitted_rows},
                {
                    "normal_monthly_submission",
                    "missing_amount_proxy",
                    "electricity_intensity_spike",
                    "unit_error_blocked",
                },
            )
            self.assertTrue(all(row["source_row_id"].startswith("SRC-202606-") for row in submitted_rows))

            expected_effects = read_csv(batch_dir / "expected_effects.csv")
            self.assertEqual(len(expected_effects), 4)
            self.assertEqual(
                {row["expected_queue_item_type"] for row in expected_effects},
                {"", "PROXY_REVIEW", "ANOMALY_REVIEW", "FIELD_REVIEW"},
            )

            source_trace = read_csv(batch_dir / "source_trace.csv")
            self.assertEqual(len(source_trace), 4)
            self.assertEqual({row["source_table"] for row in source_trace}, {"submitted_rows"})

            injection_batch_rows = read_jsonl(run_dir / "artifacts" / "injections" / "injection_batches.jsonl")
            self.assertEqual(len(injection_batch_rows), 1)
            self.assertEqual(injection_batch_rows[0]["batch_id"], "IB-202606-0042")
            self.assertEqual(injection_batch_rows[0]["row_count"], 4)

            submitted_jsonl_path = run_dir / "artifacts" / "injections" / "submitted_rows.jsonl"
            submitted_jsonl_rows = read_jsonl(submitted_jsonl_path)
            self.assertEqual(len(submitted_jsonl_rows), 4)
            self.assertEqual({row["batch_id"] for row in submitted_jsonl_rows}, {"IB-202606-0042"})
            self.assertIsNone(
                next(row for row in submitted_jsonl_rows if row["effect_type"] == "missing_amount_proxy")[
                    "total_power"
                ]
            )

            expected_effect_rows = read_jsonl(run_dir / "artifacts" / "injections" / "expected_effects.jsonl")
            self.assertEqual(len(expected_effect_rows), 4)
            self.assertIn(None, {row["expected_queue_item_type"] for row in expected_effect_rows})

            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertIn("injections", manifest["output_contract"])
            artifacts_by_id = {artifact["artifact_id"]: artifact for artifact in manifest["artifacts"]}
            self.assertEqual(
                artifacts_by_id["injection_batches"]["path"],
                "artifacts/injections/injection_batches.jsonl",
            )
            self.assertEqual(artifacts_by_id["injection_batches"]["role"], "injections")
            self.assertEqual(artifacts_by_id["injection_batches"]["row_count"], 1)
            self.assertEqual(artifacts_by_id["submitted_rows"]["path"], "artifacts/injections/submitted_rows.jsonl")
            self.assertEqual(artifacts_by_id["submitted_rows"]["row_count"], 4)
            self.assertEqual(artifacts_by_id["submitted_rows"]["sha256"], sha256_file(submitted_jsonl_path))
            self.assertEqual(artifacts_by_id["expected_effects"]["path"], "artifacts/injections/expected_effects.jsonl")
            self.assertEqual(artifacts_by_id["source_trace"]["path"], "artifacts/injections/source_trace.jsonl")

            self.assertEqual(result.record_counts["injections/IB-202606-0042/submitted_rows.csv"], 4)
            self.assertEqual(result.record_counts["injections/IB-202606-0042/expected_effects.csv"], 4)
            self.assertEqual(result.record_counts["artifacts/injections/submitted_rows.jsonl"], 4)

    def test_injection_batch_generation_is_reproducible_by_seed(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first_run = Path(tmpdir) / "first"
            second_run = Path(tmpdir) / "second"
            generate_db_seed_run(out_dir=first_run, seed=1, profile_name="anomaly_mvp_v1")
            generate_db_seed_run(out_dir=second_run, seed=1, profile_name="anomaly_mvp_v1")

            first = generate_injection_batch(
                run_dir=first_run,
                scenario_name="monthly_variation",
                period="2026-06",
                seed=7,
            )
            second = generate_injection_batch(
                run_dir=second_run,
                scenario_name="monthly_variation",
                period="2026-06",
                seed=7,
            )

            self.assertEqual(first.batch_id, second.batch_id)
            self.assertEqual(
                (first_run / "injections" / first.batch_id / "submitted_rows.csv").read_text(encoding="utf-8"),
                (second_run / "injections" / second.batch_id / "submitted_rows.csv").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                (first_run / "injections" / first.batch_id / "expected_effects.csv").read_text(encoding="utf-8"),
                (second_run / "injections" / second.batch_id / "expected_effects.csv").read_text(encoding="utf-8"),
            )

    def test_different_seed_changes_submitted_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"
            generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")

            first = generate_injection_batch(
                run_dir=run_dir,
                scenario_name="monthly_variation",
                period="2026-06",
                seed=7,
            )
            second = generate_injection_batch(
                run_dir=run_dir,
                scenario_name="monthly_variation",
                period="2026-06",
                seed=8,
            )

            self.assertNotEqual(
                (run_dir / "injections" / first.batch_id / "submitted_rows.csv").read_text(encoding="utf-8"),
                (run_dir / "injections" / second.batch_id / "submitted_rows.csv").read_text(encoding="utf-8"),
            )
            submitted_rows = read_jsonl(run_dir / "artifacts" / "injections" / "submitted_rows.jsonl")
            self.assertEqual({row["batch_id"] for row in submitted_rows}, {first.batch_id, second.batch_id})
            self.assertEqual(len(submitted_rows), 8)
            self.assertEqual(len({row["source_row_id"] for row in submitted_rows}), 8)
            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            artifacts_by_id = {artifact["artifact_id"]: artifact for artifact in manifest["artifacts"]}
            self.assertEqual(artifacts_by_id["submitted_rows"]["row_count"], 8)

    def test_cli_inject_command_creates_batch(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"
            generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")

            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.synthetic_data",
                    "inject",
                    "--run-dir",
                    str(run_dir),
                    "--scenario-name",
                    "monthly_variation",
                    "--period",
                    "2026-06",
                    "--seed",
                    "42",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn("[OK] injection batch generated:", completed.stdout)
            self.assertTrue((run_dir / "injections" / "IB-202606-0042" / "injection_batch.json").exists())

    def test_cli_analyze_injection_command_projects_batch_to_analysis_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"
            generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")
            generate_injection_batch(
                run_dir=run_dir,
                scenario_name="monthly_variation",
                period="2026-06",
                seed=42,
            )

            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.synthetic_data",
                    "analyze-injection",
                    "--run-dir",
                    str(run_dir),
                    "--batch-id",
                    "IB-202606-0042",
                ],
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn("[OK] injection analysis generated:", completed.stdout)
            analysis_runs = read_csv(run_dir / "exports" / "analysis" / "analysis_runs.csv")
            self.assertEqual(analysis_runs[-1]["analysis_run_id"], "AR-0002")
            self.assertEqual(analysis_runs[-1]["input_source"], "injection_batch")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


if __name__ == "__main__":
    unittest.main()
