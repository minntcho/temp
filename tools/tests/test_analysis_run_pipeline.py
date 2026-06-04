from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.synthetic_data.generator import generate_db_seed_run
from tools.synthetic_data.hash_utils import sha256_file
from tools.synthetic_data.injection_analysis import analyze_injection_batch
from tools.synthetic_data.injection_batches import generate_injection_batch
from tools.synthetic_data.jsonl_io import read_jsonl
from tools.synthetic_data.manifest_validator import validate_manifest_bundle
from tools.synthetic_data.schema import ANALYSIS_FILES, REVIEW_CONTEXT_FILES


class AnalysisRunPipelineTest(unittest.TestCase):
    def test_generates_initial_analysis_artifacts_from_anomaly_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"

            result = generate_db_seed_run(out_dir=out_dir, seed=1, profile_name="anomaly_mvp_v1")

            for file_name in ANALYSIS_FILES:
                self.assertTrue((out_dir / "exports" / "analysis" / file_name).exists(), file_name)
                self.assertFalse((out_dir / "analysis" / file_name).exists(), file_name)

            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                manifest["output_contract"],
                ["db_seed", "source_trace", "evaluation", "analysis", "review_context"],
            )
            self.assertEqual(manifest["analysis_files"], list(ANALYSIS_FILES))
            self.assertEqual(manifest["review_context_files"], list(REVIEW_CONTEXT_FILES))

            analysis_runs = read_csv(out_dir / "exports" / "analysis" / "analysis_runs.csv")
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

            initial_results = read_csv(out_dir / "exports" / "analysis" / "initial_analysis_results.csv")
            self.assertEqual(len(initial_results), 4)
            self.assertEqual(
                {row["reason_code"] for row in initial_results},
                {"intensity_spike", "gradual_drift", "unit_error", "missing_amount"},
            )
            proxy_results = [row for row in initial_results if row["proxy_used"] == "true"]
            self.assertEqual(len(proxy_results), 1)
            self.assertEqual(proxy_results[0]["target_type"], "field_value")
            self.assertEqual(proxy_results[0]["target_id"], "ACT-9203.total_power")
            self.assertEqual(proxy_results[0]["raw_value"], "")
            self.assertEqual(proxy_results[0]["normalized_value"], "12400")
            self.assertEqual(proxy_results[0]["proxy_value"], "12400")
            self.assertEqual(proxy_results[0]["proxy_reason"], "company_baseline_proxy")

            non_proxy_results = [row for row in initial_results if row["proxy_used"] == "false"]
            self.assertEqual(len(non_proxy_results), 3)
            self.assertTrue(all(row["target_type"] == "monthly_observation" for row in non_proxy_results))
            self.assertTrue(all(row["target_id"].startswith("OBS-") for row in non_proxy_results))

            queue_items = read_csv(out_dir / "exports" / "analysis" / "review_queue_items.csv")
            self.assertEqual(len(queue_items), 4)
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
            self.assertEqual(item_by_reason["missing_amount"]["item_type"], "PROXY_REVIEW")
            self.assertEqual(item_by_reason["missing_amount"]["auto_status"], "AUTO_WATCH")

            self.assertEqual(result.record_counts["exports/analysis/analysis_runs.csv"], 1)
            self.assertEqual(result.record_counts["exports/analysis/initial_analysis_results.csv"], 4)
            self.assertEqual(result.record_counts["exports/analysis/review_queue_items.csv"], 4)

            review_context_rows = read_csv(
                out_dir / "exports" / "review_context" / "submission_analysis_queue_links.csv"
            )
            review_context_jsonl = read_jsonl(
                out_dir / "artifacts" / "review_context" / "submission_analysis_queue_links.jsonl"
            )
            self.assertEqual(len(review_context_rows), 2)
            self.assertEqual(len(review_context_jsonl), 2)
            self.assertEqual(
                normalize_rows(review_context_rows),
                normalize_rows(review_context_jsonl),
            )
            self.assertEqual({row["queue_item_id"] for row in review_context_rows}, {"RQ-0001", "RQ-0003"})
            self.assertEqual(
                {row["field_path"] for row in review_context_rows},
                {"activity_data.total_power", "activity_data.total_lng"},
            )
            self.assertEqual({row["source"] for row in review_context_rows}, {"synthetic_generator"})
            self.assertTrue(all(row["created_at"] for row in review_context_rows))
            self.assertTrue(all("link_id" not in row for row in review_context_jsonl))

            artifacts_by_id = {artifact["artifact_id"]: artifact for artifact in manifest["artifacts"]}
            link_artifact = artifacts_by_id["submission_analysis_queue_links"]
            self.assertEqual(link_artifact["role"], "review_context")
            self.assertEqual(link_artifact["path"], "artifacts/review_context/submission_analysis_queue_links.jsonl")
            self.assertEqual(link_artifact["import_target"], "submission_analysis_queue_links")
            self.assertEqual(
                link_artifact["depends_on"],
                [
                    "submissions",
                    "activity_data",
                    "analysis_runs",
                    "initial_analysis_results",
                    "review_queue_items",
                ],
            )
            self.assertEqual(link_artifact["row_count"], 2)
            self.assertEqual(
                result.record_counts["exports/review_context/submission_analysis_queue_links.csv"],
                2,
            )
            self.assertEqual(
                result.record_counts["artifacts/review_context/submission_analysis_queue_links.jsonl"],
                2,
            )
            validation = validate_manifest_bundle(out_dir)
            self.assertEqual(validation.artifact_count, len(manifest["artifacts"]))

    def test_projects_injection_batch_into_new_analysis_run_and_review_queue(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "anomaly_mvp_v1_seed_1"
            generate_db_seed_run(out_dir=out_dir, seed=1, profile_name="anomaly_mvp_v1")
            batch = generate_injection_batch(
                run_dir=out_dir,
                scenario_name="monthly_variation",
                period="2026-06",
                seed=42,
            )

            result = analyze_injection_batch(run_dir=out_dir, batch_id=batch.batch_id)

            self.assertEqual(result.analysis_run_id, "AR-0002")

            analysis_runs = read_csv(out_dir / "exports" / "analysis" / "analysis_runs.csv")
            self.assertEqual(len(analysis_runs), 2)
            self.assertEqual(
                analysis_runs[-1],
                {
                    "analysis_run_id": "AR-0002",
                    "artifact_run_id": "anomaly_mvp_v1_seed_1",
                    "profile_name": "anomaly_mvp_v1",
                    "input_source": "injection_batch",
                    "started_at": "2026-05-29T12:00:00",
                    "finished_at": "2026-05-29T12:00:00",
                    "status": "COMPLETED",
                },
            )

            metadata = json.loads((out_dir / "analysis" / "analysis_run_metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(metadata["runs"][-1]["analysis_run_id"], "AR-0002")
            self.assertEqual(metadata["runs"][-1]["batch_id"], "IB-202606-0042")
            self.assertEqual(metadata["runs"][-1]["detector_version"], "injection_detector_stub_v1")
            self.assertEqual(metadata["runs"][-1]["proxy_policy_version"], "company_baseline_proxy_v1")

            initial_results = [
                row
                for row in read_csv(out_dir / "exports" / "analysis" / "initial_analysis_results.csv")
                if row["analysis_run_id"] == "AR-0002"
            ]
            self.assertEqual(len(initial_results), 4)
            self.assertEqual(
                {row["reason_code"] for row in initial_results},
                {"normal_submission", "missing_amount", "intensity_spike", "unit_error"},
            )
            self.assertEqual({row["target_type"] for row in initial_results}, {"submitted_activity_row"})

            clear_result = next(row for row in initial_results if row["reason_code"] == "normal_submission")
            self.assertEqual(clear_result["auto_status"], "AUTO_CLEAR")
            self.assertEqual(clear_result["proxy_used"], "false")

            proxy_result = next(row for row in initial_results if row["reason_code"] == "missing_amount")
            self.assertEqual(proxy_result["auto_status"], "AUTO_WATCH")
            self.assertEqual(proxy_result["raw_value"], "")
            self.assertEqual(proxy_result["normalized_value"], proxy_result["proxy_value"])
            self.assertEqual(proxy_result["proxy_used"], "true")
            self.assertEqual(proxy_result["proxy_reason"], "company_baseline_proxy")

            queue_items = [
                row
                for row in read_csv(out_dir / "exports" / "analysis" / "review_queue_items.csv")
                if row["analysis_run_id"] == "AR-0002"
            ]
            self.assertEqual(len(queue_items), 3)
            self.assertEqual(
                {row["item_type"] for row in queue_items},
                {"PROXY_REVIEW", "ANOMALY_REVIEW", "FIELD_REVIEW"},
            )
            self.assertNotIn(clear_result["initial_result_id"], {row["initial_result_id"] for row in queue_items})
            self.assertEqual({row["review_status"] for row in queue_items}, {"UNREVIEWED"})
            self.assertEqual({row["resolution_status"] for row in queue_items}, {"OPEN"})

            self.assertEqual(result.record_counts["exports/analysis/analysis_runs.csv"], 2)
            self.assertEqual(result.record_counts["exports/analysis/initial_analysis_results.csv"], 8)
            self.assertEqual(result.record_counts["exports/analysis/review_queue_items.csv"], 7)
            self.assertEqual(result.record_counts["artifacts/analysis/analysis_runs.jsonl"], 2)
            self.assertEqual(result.record_counts["artifacts/analysis/initial_analysis_results.jsonl"], 8)
            self.assertEqual(result.record_counts["artifacts/analysis/review_queue_items.jsonl"], 7)

            analysis_runs_jsonl_path = out_dir / "artifacts" / "analysis" / "analysis_runs.jsonl"
            analysis_runs_jsonl = read_jsonl(analysis_runs_jsonl_path)
            self.assertEqual(len(analysis_runs_jsonl), 2)
            self.assertEqual(analysis_runs_jsonl[-1]["analysis_run_id"], "AR-0002")
            self.assertEqual(analysis_runs_jsonl[-1]["input_source"], "injection_batch")

            initial_results_jsonl = read_jsonl(out_dir / "artifacts" / "analysis" / "initial_analysis_results.jsonl")
            self.assertEqual(len(initial_results_jsonl), 8)
            proxy_result_jsonl = next(
                row
                for row in initial_results_jsonl
                if row["analysis_run_id"] == "AR-0002" and row["reason_code"] == "missing_amount"
            )
            self.assertIsNone(proxy_result_jsonl["raw_value"])
            self.assertTrue(proxy_result_jsonl["proxy_used"])

            queue_items_jsonl = read_jsonl(out_dir / "artifacts" / "analysis" / "review_queue_items.jsonl")
            self.assertEqual(len(queue_items_jsonl), 7)
            self.assertEqual(
                {row["analysis_run_id"] for row in queue_items_jsonl if row["analysis_run_id"] == "AR-0002"},
                {"AR-0002"},
            )

            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            artifacts_by_id = {artifact["artifact_id"]: artifact for artifact in manifest["artifacts"]}
            self.assertEqual(artifacts_by_id["analysis_runs"]["row_count"], 2)
            self.assertEqual(artifacts_by_id["analysis_runs"]["sha256"], sha256_file(analysis_runs_jsonl_path))
            self.assertEqual(artifacts_by_id["initial_analysis_results"]["row_count"], 8)
            self.assertEqual(artifacts_by_id["review_queue_items"]["row_count"], 7)

    def test_generates_optional_review_outcome_artifacts_from_rule_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_profile_path = Path("tools/synthetic_data/profiles/anomaly_mvp_v1.json")
            profile = json.loads(base_profile_path.read_text(encoding="utf-8"))
            profile["profile_name"] = "review_outcomes_profile"
            profile["analysis"]["review_outcomes"] = [
                {
                    "reason_code": "missing_amount",
                    "action": "ACCEPT_PROXY",
                    "review_reason": "proxy_reasonable",
                    "comment": "accepted baseline proxy",
                    "applied_unit": "kWh",
                },
                {
                    "reason_code": "unit_error",
                    "action": "REQUEST_EVIDENCE",
                    "review_reason": "supplier evidence required",
                    "comment": "need meter backup",
                },
            ]
            profile_path = Path(tmpdir) / "review_outcomes_profile.json"
            profile_path.write_text(json.dumps(profile), encoding="utf-8")
            out_dir = Path(tmpdir) / "review_outcomes_seed_1"

            result = generate_db_seed_run(
                out_dir=out_dir,
                seed=1,
                profile_name="review_outcomes_profile",
                profile_path=profile_path,
            )

            validation = validate_manifest_bundle(out_dir)
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            artifacts_by_id = {artifact["artifact_id"]: artifact for artifact in manifest["artifacts"]}
            self.assertIn("review_events", artifacts_by_id)
            self.assertIn("applied_results", artifacts_by_id)
            self.assertEqual(artifacts_by_id["review_events"]["path"], "artifacts/analysis/review_events.jsonl")
            self.assertEqual(artifacts_by_id["review_events"]["import_target"], "analysis_review_events")
            self.assertEqual(
                artifacts_by_id["review_events"]["depends_on"],
                ["analysis_runs", "review_queue_items"],
            )
            self.assertEqual(
                artifacts_by_id["applied_results"]["depends_on"],
                ["analysis_runs", "review_queue_items", "initial_analysis_results", "review_events"],
            )
            self.assertEqual(manifest["analysis_files"], list(ANALYSIS_FILES))
            self.assertEqual(validation.artifact_count, len(manifest["artifacts"]))

            review_events = read_jsonl(out_dir / "artifacts" / "analysis" / "review_events.jsonl")
            applied_results = read_jsonl(out_dir / "artifacts" / "analysis" / "applied_results.jsonl")
            initial_results = read_jsonl(out_dir / "artifacts" / "analysis" / "initial_analysis_results.jsonl")
            queue_items = read_jsonl(out_dir / "artifacts" / "analysis" / "review_queue_items.jsonl")
            initial_by_reason = {row["reason_code"]: row for row in initial_results}
            queue_by_initial = {row["initial_result_id"]: row for row in queue_items}

            self.assertEqual(result.record_counts["artifacts/analysis/review_events.jsonl"], 2)
            self.assertEqual(result.record_counts["artifacts/analysis/applied_results.jsonl"], 1)
            self.assertEqual([row["review_event_id"] for row in review_events], ["REV-0001", "REV-0002"])

            proxy_initial = initial_by_reason["missing_amount"]
            proxy_event = next(row for row in review_events if row["action"] == "ACCEPT_PROXY")
            self.assertEqual(proxy_event["review_status"], "ACCEPTED_EXCEPTION")
            self.assertEqual(proxy_event["resolution_status"], "RESOLVED")
            self.assertEqual(proxy_event["queue_item_id"], queue_by_initial[proxy_initial["initial_result_id"]]["queue_item_id"])

            self.assertEqual(len(applied_results), 1)
            self.assertEqual(applied_results[0]["initial_result_id"], proxy_initial["initial_result_id"])
            self.assertEqual(applied_results[0]["review_event_id"], proxy_event["review_event_id"])
            self.assertEqual(applied_results[0]["applied_value"], proxy_initial["normalized_value"])
            self.assertEqual(applied_results[0]["applied_policy"], "ACCEPT_PROXY")

            unit_error_event = next(row for row in review_events if row["action"] == "REQUEST_EVIDENCE")
            self.assertEqual(unit_error_event["review_status"], "NEEDS_EVIDENCE")
            self.assertEqual(unit_error_event["resolution_status"], "RFI_PENDING")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def normalize_rows(rows: list[dict[str, object]]) -> list[dict[str, str]]:
    return [
        {key: "" if value is None else str(value) for key, value in row.items()}
        for row in rows
    ]


if __name__ == "__main__":
    unittest.main()
