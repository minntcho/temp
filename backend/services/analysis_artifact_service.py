from __future__ import annotations

import csv
import os
from pathlib import Path


REVIEW_EVENT_HEADERS = [
    "review_event_id",
    "analysis_run_id",
    "queue_item_id",
    "reviewer_id",
    "action",
    "review_status",
    "resolution_status",
    "review_reason",
    "comment",
    "created_at",
]

APPLIED_RESULT_HEADERS = [
    "applied_id",
    "analysis_run_id",
    "queue_item_id",
    "initial_result_id",
    "applied_value",
    "applied_unit",
    "applied_policy",
    "applied_by",
    "applied_at",
]


class AnalysisArtifactService:
    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir
        self.analysis_dir = self._csv_dir("analysis")

    @classmethod
    def from_environment(cls) -> "AnalysisArtifactService":
        configured = os.getenv("ANALYSIS_ARTIFACT_RUN_DIR") or os.getenv("ANOMALY_ARTIFACT_RUN_DIR")
        if configured:
            return cls(Path(configured))

        repo_root = Path(__file__).resolve().parents[2]
        return cls(repo_root / "out" / "synthetic_runs" / "anomaly_mvp_v1_seed_1")

    def list_runs(self) -> list[dict[str, str]]:
        return self._read_analysis_csv("analysis_runs.csv")

    def get_run(self, analysis_run_id: str) -> dict[str, str]:
        for run in self.list_runs():
            if run["analysis_run_id"] == analysis_run_id:
                return run
        raise KeyError(f"analysis run not found: {analysis_run_id}")

    def list_initial_results(self, analysis_run_id: str) -> list[dict[str, str]]:
        self.get_run(analysis_run_id)
        return [
            row
            for row in self._read_analysis_csv("initial_analysis_results.csv")
            if row["analysis_run_id"] == analysis_run_id
        ]

    def list_review_queue_items(self, analysis_run_id: str) -> list[dict[str, str]]:
        self.get_run(analysis_run_id)
        queue_items = [
            row
            for row in self._read_analysis_csv("review_queue_items.csv")
            if row["analysis_run_id"] == analysis_run_id
        ]
        latest_events = self._latest_review_events_by_queue_item(analysis_run_id)

        projected_items = []
        for row in queue_items:
            latest_event = latest_events.get(row["queue_item_id"])
            if latest_event:
                projected_items.append(
                    {
                        **row,
                        "review_status": latest_event["review_status"],
                        "resolution_status": latest_event["resolution_status"],
                    }
                )
            else:
                projected_items.append(row)
        return projected_items

    def get_review_queue_item(self, analysis_run_id: str, queue_item_id: str) -> dict[str, str]:
        for queue_item in self.list_review_queue_items(analysis_run_id):
            if queue_item["queue_item_id"] == queue_item_id:
                return queue_item
        raise KeyError(f"review queue item not found: {queue_item_id}")

    def list_review_events(self, analysis_run_id: str, queue_item_id: str) -> list[dict[str, str]]:
        self.get_review_queue_item(analysis_run_id, queue_item_id)
        return [
            row
            for row in self._read_optional_analysis_csv("review_events.csv")
            if row["analysis_run_id"] == analysis_run_id and row["queue_item_id"] == queue_item_id
        ]

    def append_review_event(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        event: dict[str, str],
    ) -> dict[str, str]:
        self.get_review_queue_item(analysis_run_id, queue_item_id)
        existing_events = self._read_optional_analysis_csv("review_events.csv")
        review_event = {
            "review_event_id": f"REV-{len(existing_events) + 1:04d}",
            "analysis_run_id": analysis_run_id,
            "queue_item_id": queue_item_id,
            "reviewer_id": event["reviewer_id"],
            "action": event["action"],
            "review_status": event["review_status"],
            "resolution_status": event["resolution_status"],
            "review_reason": event["review_reason"],
            "comment": event.get("comment", ""),
            "created_at": event["created_at"],
        }
        self._append_analysis_csv("review_events.csv", REVIEW_EVENT_HEADERS, review_event)
        return review_event

    def append_applied_result(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        result: dict[str, str],
    ) -> dict[str, str]:
        queue_item = self.get_review_queue_item(analysis_run_id, queue_item_id)
        existing_results = self._read_optional_analysis_csv("applied_results.csv")
        applied_result = {
            "applied_id": f"APP-{len(existing_results) + 1:04d}",
            "analysis_run_id": analysis_run_id,
            "queue_item_id": queue_item_id,
            "initial_result_id": queue_item["initial_result_id"],
            "applied_value": result["applied_value"],
            "applied_unit": result["applied_unit"],
            "applied_policy": result["applied_policy"],
            "applied_by": result["applied_by"],
            "applied_at": result["applied_at"],
        }
        self._append_analysis_csv("applied_results.csv", APPLIED_RESULT_HEADERS, applied_result)
        return applied_result

    def get_review_queue_comparison(self, analysis_run_id: str, queue_item_id: str) -> dict[str, str]:
        queue_item = self.get_review_queue_item(analysis_run_id, queue_item_id)
        initial_result = self._get_initial_result(analysis_run_id, queue_item["initial_result_id"])
        applied_result = self._latest_applied_result(analysis_run_id, queue_item_id)

        initial_value = self._initial_comparison_value(initial_result)
        initial_policy = "PROXY_USED" if initial_result.get("proxy_used") == "true" else initial_result["auto_status"]
        final_value = applied_result["applied_value"] if applied_result else ""
        applied_policy = applied_result["applied_policy"] if applied_result else ""

        difference_type = self._difference_type(
            initial_value=initial_value,
            final_value=final_value,
            applied_policy=applied_policy,
            review_status=queue_item["review_status"],
            resolution_status=queue_item["resolution_status"],
        )

        return {
            "queue_item_id": queue_item_id,
            "analysis_run_id": analysis_run_id,
            "initial_result_id": initial_result["initial_result_id"],
            "target_type": queue_item["target_type"],
            "target_id": queue_item["target_id"],
            "item_type": queue_item["item_type"],
            "raw_value": initial_result["raw_value"],
            "initial_value": initial_value,
            "initial_policy": initial_policy,
            "final_value": final_value,
            "applied_policy": applied_policy,
            "review_status": queue_item["review_status"],
            "resolution_status": queue_item["resolution_status"],
            "difference_type": difference_type,
            "difference_summary": self._difference_summary(difference_type, applied_policy),
        }

    def _read_analysis_csv(self, file_name: str) -> list[dict[str, str]]:
        path = self.analysis_dir / file_name
        if not path.exists():
            raise FileNotFoundError(f"missing analysis artifact file: {path}")

        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def _read_optional_analysis_csv(self, file_name: str) -> list[dict[str, str]]:
        path = self.analysis_dir / file_name
        if not path.exists() or path.stat().st_size == 0:
            return []

        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def _append_analysis_csv(self, file_name: str, headers: list[str], row: dict[str, str]) -> None:
        path = self.analysis_dir / file_name
        path.parent.mkdir(parents=True, exist_ok=True)
        needs_header = not path.exists() or path.stat().st_size == 0

        with path.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            if needs_header:
                writer.writeheader()
            writer.writerow(row)

    def _csv_dir(self, section: str) -> Path:
        preferred = self.run_dir / "exports" / section
        legacy = self.run_dir / section
        if preferred.exists() or not legacy.exists():
            return preferred
        return legacy

    def _latest_review_events_by_queue_item(self, analysis_run_id: str) -> dict[str, dict[str, str]]:
        latest_events: dict[str, dict[str, str]] = {}
        for event in self._read_optional_analysis_csv("review_events.csv"):
            if event["analysis_run_id"] == analysis_run_id:
                latest_events[event["queue_item_id"]] = event
        return latest_events

    def _get_initial_result(self, analysis_run_id: str, initial_result_id: str) -> dict[str, str]:
        for initial_result in self.list_initial_results(analysis_run_id):
            if initial_result["initial_result_id"] == initial_result_id:
                return initial_result
        raise KeyError(f"initial analysis result not found: {initial_result_id}")

    def _latest_applied_result(self, analysis_run_id: str, queue_item_id: str) -> dict[str, str] | None:
        latest_result = None
        for result in self._read_optional_analysis_csv("applied_results.csv"):
            if result["analysis_run_id"] == analysis_run_id and result["queue_item_id"] == queue_item_id:
                latest_result = result
        return latest_result

    @staticmethod
    def _initial_comparison_value(initial_result: dict[str, str]) -> str:
        if initial_result.get("proxy_used") == "true" and initial_result.get("proxy_value"):
            return initial_result["proxy_value"]
        return initial_result["normalized_value"]

    @staticmethod
    def _difference_type(
        *,
        initial_value: str,
        final_value: str,
        applied_policy: str,
        review_status: str,
        resolution_status: str,
    ) -> str:
        if applied_policy:
            if final_value == initial_value:
                return "NO_VALUE_CHANGE"
            return "CORRECTED_VALUE"
        if review_status == "NEEDS_EVIDENCE" or resolution_status == "RFI_PENDING":
            return "UNRESOLVED"
        return "NOT_APPLIED"

    @staticmethod
    def _difference_summary(difference_type: str, applied_policy: str) -> str:
        if difference_type == "NO_VALUE_CHANGE":
            return f"final value matches initial analysis via {applied_policy}"
        if difference_type == "CORRECTED_VALUE":
            return f"final value differs from initial analysis via {applied_policy}"
        if difference_type == "UNRESOLVED":
            return "review is waiting for evidence and no applied result exists"
        return "no applied result exists"
