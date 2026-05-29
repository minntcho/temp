from __future__ import annotations

import csv
import os
from pathlib import Path


class AnalysisArtifactService:
    def __init__(self, run_dir: Path) -> None:
        self.run_dir = run_dir
        self.analysis_dir = run_dir / "analysis"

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
        return [
            row
            for row in self._read_analysis_csv("review_queue_items.csv")
            if row["analysis_run_id"] == analysis_run_id
        ]

    def _read_analysis_csv(self, file_name: str) -> list[dict[str, str]]:
        path = self.analysis_dir / file_name
        if not path.exists():
            raise FileNotFoundError(f"missing analysis artifact file: {path}")

        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
