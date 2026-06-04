from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Any


class AnomalyArtifactService:
    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir
        self.evaluation_dir = self._csv_dir("evaluation")

    @classmethod
    def from_environment(cls) -> "AnomalyArtifactService":
        configured = os.getenv("ANOMALY_ARTIFACT_RUN_DIR")
        if configured:
            return cls(Path(configured))

        repo_root = Path(__file__).resolve().parents[2]
        return cls(repo_root / "out" / "synthetic_runs" / "anomaly_mvp_v1_seed_1")

    def list_candidates(self) -> list[dict[str, str]]:
        return self._read_evaluation_csv("anomaly_candidates.csv")

    def get_candidate(self, candidate_id: str) -> dict[str, str]:
        for candidate in self.list_candidates():
            if candidate["candidate_id"] == candidate_id:
                return candidate
        raise KeyError(f"anomaly candidate not found: {candidate_id}")

    def get_candidate_evidence(self, candidate_id: str) -> dict[str, Any]:
        candidate = self.get_candidate(candidate_id)
        event = self._event_for_candidate(candidate)
        baseline_series = self._baseline_series(candidate)
        observed_series = self._observed_series(candidate)
        observed_ids = {row["observation_id"] for row in observed_series}
        source_rows = [
            row
            for row in self._read_evaluation_csv("source_to_observation_map.csv")
            if row["observation_id"] in observed_ids
        ]

        return {
            "candidate": candidate,
            "event": event,
            "baseline_series": baseline_series,
            "observed_series": observed_series,
            "source_rows": source_rows,
        }

    def _event_for_candidate(self, candidate: dict[str, str]) -> dict[str, str]:
        for event in self._read_evaluation_csv("anomaly_events.csv"):
            if (
                event["company_id"] == candidate["company_id"]
                and event["activity_type"] == candidate["activity_type"]
                and event["start_period"] == candidate["period_start"]
                and event["end_period"] == candidate["period_end"]
                and event["anomaly_type"] == candidate["reason_code"]
            ):
                return event
        raise KeyError(f"anomaly event not found for candidate: {candidate['candidate_id']}")

    def _baseline_series(self, candidate: dict[str, str]) -> list[dict[str, str]]:
        return [
            row
            for row in self._read_evaluation_csv("monthly_baseline.csv")
            if row["company_id"] == candidate["company_id"]
            and row["site_id"] == candidate["site_id"]
            and row["line_id"] == candidate["line_id"]
            and row["meter_id"] == candidate["meter_id"]
            and row["activity_type"] == candidate["activity_type"]
            and candidate["baseline_window_start"] <= row["period"] <= candidate["baseline_window_end"]
        ]

    def _observed_series(self, candidate: dict[str, str]) -> list[dict[str, str]]:
        return [
            row
            for row in self._read_evaluation_csv("monthly_observed.csv")
            if row["company_id"] == candidate["company_id"]
            and row["site_id"] == candidate["site_id"]
            and row["line_id"] == candidate["line_id"]
            and row["meter_id"] == candidate["meter_id"]
            and row["activity_type"] == candidate["activity_type"]
            and candidate["baseline_window_start"] <= row["period"] <= candidate["period_end"]
        ]

    def _read_evaluation_csv(self, file_name: str) -> list[dict[str, str]]:
        path = self.evaluation_dir / file_name
        if not path.exists():
            raise FileNotFoundError(f"missing anomaly evaluation file: {path}")

        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def _csv_dir(self, section: str) -> Path:
        preferred = self.run_dir / "exports" / section
        legacy = self.run_dir / section
        if preferred.exists() or not legacy.exists():
            return preferred
        return legacy
