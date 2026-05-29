from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.synthetic_data.generator import generate_db_seed_run
from tools.synthetic_data.schema import ANALYSIS_FILES


class AnalysisRunPipelineTest(unittest.TestCase):
    def test_generates_initial_analysis_artifacts_from_anomaly_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"

            result = generate_db_seed_run(out_dir=out_dir, seed=1, profile_name="anomaly_mvp_v1")

            for file_name in ANALYSIS_FILES:
                self.assertTrue((out_dir / "analysis" / file_name).exists(), file_name)

            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                manifest["output_contract"],
                ["db_seed", "source_trace", "evaluation", "analysis"],
            )
            self.assertEqual(manifest["analysis_files"], list(ANALYSIS_FILES))

            analysis_runs = read_csv(out_dir / "analysis" / "analysis_runs.csv")
            self.assertEqual(
                analysis_runs,
                [
                    {
                        "analysis_run_id": "AR-0001",
                        "artifact_run_id": "anomaly_mvp_v1_seed_1",
                        "profile_name": "anomaly_mvp_v1",
                        "input_source": "evaluation",
                        "started_at": "2026-05-29T10:00:00",
                        "finished_at": "2026-05-29T10:00:03",
                        "status": "COMPLETED",
                    }
                ],
            )

            initial_results = read_csv(out_dir / "analysis" / "initial_analysis_results.csv")
            self.assertEqual(len(initial_results), 3)
            self.assertEqual(
                {row["reason_code"] for row in initial_results},
                {"intensity_spike", "gradual_drift", "unit_error"},
            )
            self.assertEqual({row["proxy_used"] for row in initial_results}, {"false"})
            self.assertTrue(all(row["target_type"] == "monthly_observation" for row in initial_results))
            self.assertTrue(all(row["target_id"].startswith("OBS-") for row in initial_results))

            queue_items = read_csv(out_dir / "analysis" / "review_queue_items.csv")
            self.assertEqual(len(queue_items), 3)
            self.assertEqual(
                {row["initial_result_id"] for row in queue_items},
                {row["initial_result_id"] for row in initial_results},
            )
            self.assertEqual({row["review_status"] for row in queue_items}, {"UNREVIEWED"})
            self.assertEqual({row["resolution_status"] for row in queue_items}, {"OPEN"})

            item_by_reason = {
                initial_result["reason_code"]: queue_item
                for initial_result, queue_item in zip(initial_results, queue_items)
            }
            self.assertEqual(item_by_reason["intensity_spike"]["item_type"], "ANOMALY_REVIEW")
            self.assertEqual(item_by_reason["gradual_drift"]["item_type"], "ANOMALY_REVIEW")
            self.assertEqual(item_by_reason["unit_error"]["item_type"], "FIELD_REVIEW")

            self.assertEqual(result.record_counts["analysis/analysis_runs.csv"], 1)
            self.assertEqual(result.record_counts["analysis/initial_analysis_results.csv"], 3)
            self.assertEqual(result.record_counts["analysis/review_queue_items.csv"], 3)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


if __name__ == "__main__":
    unittest.main()
