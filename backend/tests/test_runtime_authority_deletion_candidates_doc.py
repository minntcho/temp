from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_PATH = REPO_ROOT / "docs" / "architecture" / "runtime-authority-deletion-candidates.md"

REQUIRED_ENTRIES = {
    "backend/database/triggers.sql",
    "backend/database/connection.py:init_triggers",
    "backend/routes/analysis_runs.py:ANALYSIS_READ_SOURCE=artifact",
    "backend/services/analysis_artifact_service.py",
    "backend/services/review_queue_service.py:ValidationLog bridge projection",
    "backend/services/x_resolution_service.py:ValidationLog bridge consumer",
    "database.models.ValidationLog",
    "database.models.AuditLog",
    "SCHEMA_BOOTSTRAP_MODE=legacy",
}


def test_runtime_authority_deletion_candidate_registry_covers_known_legacy_paths():
    text = DOC_PATH.read_text(encoding="utf-8")

    missing = sorted(entry for entry in REQUIRED_ENTRIES if entry not in text)

    assert missing == []
