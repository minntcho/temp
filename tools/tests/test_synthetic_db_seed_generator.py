from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.synthetic_data.generator import generate_db_seed_run
from tools.synthetic_data.hash_utils import sha256_file
from tools.synthetic_data.jsonl_io import read_jsonl
from tools.synthetic_data.schema import DB_SEED_FILES, SOURCE_TRACE_FILES


class SyntheticDbSeedGeneratorTest(unittest.TestCase):
    def test_generates_db_seed_contract_for_review_smoke_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "review_smoke_seed_1"

            result = generate_db_seed_run(out_dir=out_dir, seed=1, profile_name="review_smoke")

            self.assertEqual(result.run_id, "review_smoke_seed_1")
            self.assertTrue((out_dir / "manifest.json").exists())
            self.assertTrue((out_dir / "generation_report.json").exists())

            for file_name in DB_SEED_FILES:
                self.assertTrue((out_dir / "exports" / "db_seed" / file_name).exists(), file_name)
                self.assertFalse((out_dir / "db_seed" / file_name).exists(), file_name)
            for file_name in SOURCE_TRACE_FILES:
                self.assertTrue((out_dir / "exports" / "source_trace" / file_name).exists(), file_name)
                self.assertFalse((out_dir / "source_trace" / file_name).exists(), file_name)

            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["generator"], "rkbuhtig_synthetic_db_seed")
            self.assertEqual(manifest["manifest_version"], "1.0")
            self.assertEqual(manifest["bundle_id"], "review_smoke_seed_1")
            self.assertEqual(manifest["import_policy"], "replace_bundle")
            self.assertEqual(manifest["seed"], 1)
            self.assertEqual(manifest["output_contract"], ["db_seed", "source_trace"])
            artifacts_by_id = {artifact["artifact_id"]: artifact for artifact in manifest["artifacts"]}
            self.assertEqual(set(artifacts_by_id), {
                "companies",
                "sites",
                "products",
                "submissions",
                "activity_data",
                "validation_logs",
                "source_to_seed_map",
            })
            submissions_entry = artifacts_by_id["submissions"]
            submissions_jsonl = out_dir / submissions_entry["path"]
            self.assertEqual(submissions_entry["path"], "artifacts/db_seed/submissions.jsonl")
            self.assertEqual(submissions_entry["format"], "jsonl")
            self.assertEqual(submissions_entry["role"], "db_seed")
            self.assertEqual(submissions_entry["schema_version"], "1.0")
            self.assertEqual(submissions_entry["row_count"], 6)
            self.assertEqual(submissions_entry["sha256"], sha256_file(submissions_jsonl))
            self.assertEqual(submissions_entry["depends_on"], ["companies", "sites", "products"])

            exports_by_id = {export["export_id"]: export for export in manifest["exports"]}
            self.assertEqual(set(exports_by_id), {
                "activity_data_csv",
                "companies_csv",
                "products_csv",
                "sites_csv",
                "source_to_seed_map_csv",
                "submissions_csv",
                "validation_logs_csv",
            })
            submissions_export = exports_by_id["submissions_csv"]
            self.assertEqual(submissions_export["source_artifact_id"], "submissions")
            self.assertEqual(submissions_export["path"], "exports/db_seed/submissions.csv")
            self.assertEqual(submissions_export["format"], "csv")
            self.assertEqual(submissions_export["row_count"], 6)
            self.assertEqual(
                submissions_export["sha256"],
                sha256_file(out_dir / "exports" / "db_seed" / "submissions.csv"),
            )

            report = json.loads((out_dir / "generation_report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "created")
            self.assertEqual(report["record_counts"]["exports/db_seed/validation_logs.csv"], 6)
            self.assertEqual(report["record_counts"]["artifacts/db_seed/submissions.jsonl"], 6)

            validation_rows = read_csv(out_dir / "exports" / "db_seed" / "validation_logs.csv")
            self.assertEqual({row["status"] for row in validation_rows}, {"OPEN"})
            decisions = {
                json.loads(row["rfi_template_draft"])["decision"]
                for row in validation_rows
            }
            self.assertIn("mapped_candidate", decisions)
            self.assertIn("numeric_outlier", decisions)
            self.assertIn("evidence_required", decisions)

            raw_values = {row["raw_input"] for row in validation_rows}
            self.assertIn("铝板", raw_values)
            self.assertIn("Aluminium Sheet", raw_values)
            self.assertIn("高导热复合片", raw_values)
            self.assertIn("12000 kWh", raw_values)

            activity_rows = read_csv(out_dir / "exports" / "db_seed" / "activity_data.csv")
            self.assertEqual(activity_rows[0]["sub_id"], "9001")
            self.assertEqual(activity_rows[0]["raw_input"], "铝板")
            self.assertEqual(activity_rows[0]["normalized_material"], "")
            self.assertEqual(activity_rows[3]["total_power"], "12000")

            activity_jsonl_rows = read_jsonl(out_dir / "artifacts" / "db_seed" / "activity_data.jsonl")
            self.assertEqual(activity_jsonl_rows[0]["sub_id"], 9001)
            self.assertEqual(activity_jsonl_rows[0]["raw_input"], "铝板")
            self.assertIsNone(activity_jsonl_rows[0]["normalized_material"])
            self.assertEqual(activity_jsonl_rows[3]["total_power"], 12000)

            trace_rows = read_csv(out_dir / "exports" / "source_trace" / "source_to_seed_map.csv")
            self.assertEqual(len(trace_rows), 6)
            self.assertEqual(trace_rows[0]["seed_table"], "activity_data")
            self.assertEqual(trace_rows[0]["expected_decision"], "mapped_candidate")

    def test_generation_is_deterministic_for_same_seed(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir) / "first"
            second = Path(tmpdir) / "second"

            generate_db_seed_run(out_dir=first, seed=7, profile_name="review_smoke")
            generate_db_seed_run(out_dir=second, seed=7, profile_name="review_smoke")

            self.assertEqual(
                (first / "exports" / "db_seed" / "activity_data.csv").read_text(encoding="utf-8"),
                (second / "exports" / "db_seed" / "activity_data.csv").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                (first / "exports" / "db_seed" / "submissions.csv").read_text(encoding="utf-8"),
                (second / "exports" / "db_seed" / "submissions.csv").read_text(encoding="utf-8"),
            )


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


if __name__ == "__main__":
    unittest.main()
