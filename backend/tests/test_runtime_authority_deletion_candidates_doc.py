from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_PATH = REPO_ROOT / "docs" / "architecture" / "runtime-authority-deletion-candidates.md"

REQUIRED_ENTRIES = {
    "backend/database/connection.py:init_triggers",
    "backend/routes/analysis_runs.py:ANALYSIS_READ_SOURCE=artifact",
    "backend/services/analysis_artifact_service.py",
    "backend/services/review_queue_service.py:ValidationLog bridge projection",
    "backend/services/x_resolution_service.py:ValidationLog bridge consumer",
    "database.models.ValidationLog",
    "database.models.AuditLog",
    "SCHEMA_BOOTSTRAP_MODE=legacy",
}

RETIRED_ENTRIES = {
    "backend/database/triggers.sql": REPO_ROOT / "backend" / "database" / "triggers.sql",
}


def test_runtime_authority_deletion_candidate_registry_covers_known_legacy_paths():
    text = DOC_PATH.read_text(encoding="utf-8")

    missing = sorted(entry for entry in REQUIRED_ENTRIES if entry not in text)

    assert missing == []


def test_retired_deletion_candidates_are_documented_and_removed_from_repo():
    text = DOC_PATH.read_text(encoding="utf-8")
    assert "## Retired Candidates" in text
    retired_section = text.split("## Retired Candidates", maxsplit=1)[1]

    missing_retired_entries = sorted(
        entry for entry in RETIRED_ENTRIES if entry not in retired_section
    )
    remaining_files = sorted(
        entry for entry, path in RETIRED_ENTRIES.items() if path.exists()
    )

    assert missing_retired_entries == []
    assert remaining_files == []
