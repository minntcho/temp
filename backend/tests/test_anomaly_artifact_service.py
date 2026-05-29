from __future__ import annotations

import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from services.anomaly_artifact_service import AnomalyArtifactService
from tools.synthetic_data.generator import generate_db_seed_run


def test_lists_anomaly_candidates_from_evaluation_artifacts():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_anomaly_run(Path(tmpdir))

        service = AnomalyArtifactService(run_dir)
        candidates = service.list_candidates()

        assert len(candidates) == 3
        assert {candidate["auto_status"] for candidate in candidates} == {"AUTO_SUSPECTED", "AUTO_BLOCKED"}
        assert {candidate["reason_code"] for candidate in candidates} == {
            "intensity_spike",
            "gradual_drift",
            "unit_error",
        }


def test_returns_candidate_evidence_window():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_anomaly_run(Path(tmpdir))

        service = AnomalyArtifactService(run_dir)
        evidence = service.get_candidate_evidence("AC-0001")

        assert evidence["candidate"]["candidate_id"] == "AC-0001"
        assert evidence["event"]["anomaly_event_id"] == "AE-0001"
        assert len(evidence["baseline_series"]) == 28
        assert evidence["observed_series"][-1]["period"] == "2026-05"
        assert evidence["observed_series"][-1]["is_anomaly"] == "true"
        assert len(evidence["source_rows"]) == len(evidence["observed_series"])


def test_missing_candidate_raises_key_error():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_anomaly_run(Path(tmpdir))

        service = AnomalyArtifactService(run_dir)

        try:
            service.get_candidate("AC-NOPE")
        except KeyError as exc:
            assert "AC-NOPE" in str(exc)
        else:
            raise AssertionError("expected missing candidate to raise KeyError")


def generate_anomaly_run(base_dir: Path) -> Path:
    run_dir = base_dir / "anomaly_mvp_v1_seed_1"
    generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="anomaly_mvp_v1")
    return run_dir
