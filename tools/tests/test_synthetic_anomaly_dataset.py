from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.synthetic_data.generator import generate_db_seed_run
from tools.synthetic_data.hash_utils import sha256_file
from tools.synthetic_data.jsonl_io import read_jsonl
from tools.synthetic_data.schema import ANALYSIS_FILES, EVALUATION_FILES, REVIEW_CONTEXT_FILES


class SyntheticAnomalyDatasetTest(unittest.TestCase):
    def test_generates_anomaly_mvp_evaluation_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"

            result = generate_db_seed_run(out_dir=out_dir, seed=1, profile_name="anomaly_mvp_v1")

            self.assertEqual(result.run_id, "anomaly_mvp_v1_seed_1")
            for file_name in EVALUATION_FILES:
                self.assertTrue((out_dir / "exports" / "evaluation" / file_name).exists(), file_name)
                self.assertFalse((out_dir / "evaluation" / file_name).exists(), file_name)
            for file_name in ANALYSIS_FILES:
                self.assertTrue((out_dir / "exports" / "analysis" / file_name).exists(), file_name)
                self.assertFalse((out_dir / "analysis" / file_name).exists(), file_name)
            for file_name in REVIEW_CONTEXT_FILES:
                self.assertTrue((out_dir / "exports" / "review_context" / file_name).exists(), file_name)
                self.assertFalse((out_dir / "review_context" / file_name).exists(), file_name)

            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["profile"], "anomaly_mvp_v1")
            self.assertEqual(
                manifest["output_contract"],
                ["db_seed", "source_trace", "evaluation", "analysis", "review_context"],
            )
            self.assertEqual(manifest["analysis_files"], list(ANALYSIS_FILES))
            self.assertEqual(manifest["review_context_files"], list(REVIEW_CONTEXT_FILES))
            artifacts_by_id = {artifact["artifact_id"]: artifact for artifact in manifest["artifacts"]}
            self.assertIn("monthly_observed", artifacts_by_id)
            self.assertIn("review_queue_items", artifacts_by_id)
            self.assertIn("submission_analysis_queue_links", artifacts_by_id)
            observed_entry = artifacts_by_id["monthly_observed"]
            queue_entry = artifacts_by_id["review_queue_items"]
            link_entry = artifacts_by_id["submission_analysis_queue_links"]
            self.assertEqual(observed_entry["path"], "artifacts/evaluation/monthly_observed.jsonl")
            self.assertEqual(observed_entry["role"], "evaluation")
            self.assertEqual(observed_entry["sha256"], sha256_file(out_dir / observed_entry["path"]))
            self.assertEqual(queue_entry["path"], "artifacts/analysis/review_queue_items.jsonl")
            self.assertEqual(queue_entry["role"], "analysis")
            self.assertEqual(queue_entry["sha256"], sha256_file(out_dir / queue_entry["path"]))
            self.assertEqual(link_entry["path"], "artifacts/review_context/submission_analysis_queue_links.jsonl")
            self.assertEqual(link_entry["role"], "review_context")
            self.assertEqual(link_entry["row_count"], 2)

            company_profiles = read_csv(out_dir / "exports" / "evaluation" / "company_profiles.csv")
            self.assertEqual(len(company_profiles), 16)
            self.assertEqual(
                {row["size_class"] for row in company_profiles},
                {"enterprise", "large", "mid", "small"},
            )

            baseline_rows = read_csv(out_dir / "exports" / "evaluation" / "monthly_baseline.csv")
            self.assertGreater(len(baseline_rows), 1000)
            self.assertIn("2024-01", {row["period"] for row in baseline_rows})
            self.assertIn("2026-04", {row["period"] for row in baseline_rows})
            self.assertNotIn("2026-05", {row["period"] for row in baseline_rows})

            observed_rows = read_csv(out_dir / "exports" / "evaluation" / "monthly_observed.csv")
            current_rows = [row for row in observed_rows if row["period"] == "2026-05"]
            self.assertGreater(len(current_rows), 0)
            self.assertIn("true", {row["is_anomaly"] for row in current_rows})
            observed_jsonl_rows = read_jsonl(out_dir / "artifacts" / "evaluation" / "monthly_observed.jsonl")
            self.assertEqual(len(observed_jsonl_rows), len(observed_rows))
            self.assertIn(True, {row["is_anomaly"] for row in observed_jsonl_rows})

            event_rows = read_csv(out_dir / "exports" / "evaluation" / "anomaly_events.csv")
            self.assertEqual(
                {row["anomaly_type"] for row in event_rows},
                {"intensity_spike", "gradual_drift", "unit_error"},
            )

            confidence_rows = read_csv(out_dir / "exports" / "evaluation" / "baseline_confidence.csv")
            self.assertEqual(
                {row["baseline_confidence"] for row in confidence_rows},
                {"high", "medium", "low"},
            )

            self.assertEqual(
                result.record_counts["exports/evaluation/anomaly_candidates.csv"],
                3,
            )

            candidate_rows = read_csv(out_dir / "exports" / "evaluation" / "anomaly_candidates.csv")
            self.assertEqual({row["auto_status"] for row in candidate_rows}, {"AUTO_SUSPECTED", "AUTO_BLOCKED"})
            self.assertEqual(
                {row["reason_code"] for row in candidate_rows},
                {"intensity_spike", "gradual_drift", "unit_error"},
            )
            self.assertTrue(all(row["baseline_value"] for row in candidate_rows))
            self.assertTrue(all(row["observed_value"] for row in candidate_rows))

            review_seed_rows = read_csv(out_dir / "exports" / "evaluation" / "review_seed_cases.csv")
            self.assertEqual(len(review_seed_rows), 3)
            self.assertEqual(
                {row["expected_review_status"] for row in review_seed_rows},
                {"HUMAN_CONFIRMED", "NEEDS_EVIDENCE"},
            )

    def test_anomaly_evaluation_generation_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir) / "first"
            second = Path(tmpdir) / "second"

            generate_db_seed_run(out_dir=first, seed=11, profile_name="anomaly_mvp_v1")
            generate_db_seed_run(out_dir=second, seed=11, profile_name="anomaly_mvp_v1")

            self.assertEqual(
                (first / "exports" / "evaluation" / "monthly_observed.csv").read_text(encoding="utf-8"),
                (second / "exports" / "evaluation" / "monthly_observed.csv").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                (first / "exports" / "evaluation" / "baseline_confidence.csv").read_text(encoding="utf-8"),
                (second / "exports" / "evaluation" / "baseline_confidence.csv").read_text(encoding="utf-8"),
            )


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


if __name__ == "__main__":
    unittest.main()
