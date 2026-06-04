from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_PATH = REPO_ROOT / "docs" / "architecture" / "runtime-authority-deletion-candidates.md"

REQUIRED_ENTRIES = {
    "backend/database/connection.py:init_triggers",
    "backend/services/analysis_artifact_service.py",
    "DB-imported synthetic analysis projection bundles",
    "database.models.SubmissionAnalysisQueueLink",
    "backend/services/review_runtime_context_service.py:ValidationLog-backed context adapter",
    "backend/services/review_queue_service.py:ValidationLog bridge writer",
    "backend/services/review_queue_projection_service.py:ValidationLog legacy flat adapter",
    "backend/services/x_resolution_service.py:ValidationLog bridge consumer",
    "database.models.ValidationLog",
    "SCHEMA_BOOTSTRAP_MODE=legacy",
}

RETIRED_ENTRIES = {
    "backend/database/triggers.sql": REPO_ROOT / "backend" / "database" / "triggers.sql",
}

RETIRED_TEXT_ENTRIES = {
    "backend/routes/analysis_runs.py:ANALYSIS_READ_SOURCE=artifact",
    "database.models.AuditLog",
    "backend/services/x_resolution_service.py:ValidationLog bridge consumer",
}

RETIREMENT_WAVES = {
    "### Wave 1: Orphan/reference cleanup": {
        "backend/database/triggers.sql",
    },
    "### Wave 2: Decision receipt and audit mirror preparation": {
        "database.models.AuditLog",
    },
    "### Wave 3: Replay/artifact route split": {
        "backend/services/analysis_artifact_service.py",
        "DB-imported synthetic analysis projection bundles",
    },
    "### Wave 4: ValidationLog bridge retirement": {
        "database.models.ValidationLog",
        "database.models.SubmissionAnalysisQueueLink",
        "backend/services/review_runtime_context_service.py:ValidationLog-backed context adapter",
        "backend/services/review_queue_service.py:ValidationLog bridge writer",
        "backend/services/review_queue_projection_service.py:ValidationLog legacy flat adapter",
    },
    "### Wave 5: Legacy schema bootstrap removal": {
        "backend/database/connection.py:init_triggers",
        "SCHEMA_BOOTSTRAP_MODE=legacy",
    },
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


def test_retired_text_deletion_candidates_are_not_active_candidates():
    text = DOC_PATH.read_text(encoding="utf-8")
    active_section = text.split("## Candidates", maxsplit=1)[1].split(
        "## Retired Candidates",
        maxsplit=1,
    )[0]
    retired_section = text.split("## Retired Candidates", maxsplit=1)[1]

    missing_retired_entries = sorted(
        entry for entry in RETIRED_TEXT_ENTRIES if entry not in retired_section
    )
    active_entries = sorted(
        entry for entry in RETIRED_TEXT_ENTRIES if entry in active_section
    )

    assert missing_retired_entries == []
    assert active_entries == []


def test_runtime_authority_deletion_registry_documents_retirement_waves():
    text = DOC_PATH.read_text(encoding="utf-8")
    assert "## Retirement Waves" in text
    waves_section = text.split("## Retirement Waves", maxsplit=1)[1]

    assert "A wave is not a blanket deletion PR" in waves_section
    for wave_title, expected_entries in RETIREMENT_WAVES.items():
        assert wave_title in waves_section
        for entry in expected_entries:
            assert entry in waves_section


def test_audit_log_wave_marks_verify_authority_pinned_without_retirement():
    text = DOC_PATH.read_text(encoding="utf-8")
    wave_2_section = text.split(
        "### Wave 2: Decision receipt and audit mirror preparation",
        maxsplit=1,
    )[1]
    wave_2_section = wave_2_section.split("### Wave 3:", maxsplit=1)[0]

    assert "AuditTrail-only verify/read authority is pinned by tests" in wave_2_section
    assert "`database.models.AuditLog` -> retired" in wave_2_section


def test_artifact_route_split_wave_marks_runtime_fallback_retired():
    text = DOC_PATH.read_text(encoding="utf-8")
    wave_3_section = text.split("### Wave 3: Replay/artifact route split", maxsplit=1)[1]
    wave_3_section = wave_3_section.split("### Wave 4:", maxsplit=1)[0]

    assert "`/api/replay/analysis-runs` is the explicit artifact replay surface" in wave_3_section
    assert "`/api/analysis-runs` is DB-only" in wave_3_section
    assert "`backend/routes/analysis_runs.py` no longer imports `AnalysisArtifactService`" in wave_3_section
    assert "`ANALYSIS_READ_SOURCE=artifact` runtime fallback is retired" in wave_3_section
    assert "do not delete yet" in wave_3_section


def test_artifact_route_split_wave_tracks_db_imported_synthetic_analysis_bundles():
    text = DOC_PATH.read_text(encoding="utf-8")
    wave_3_section = text.split("### Wave 3: Replay/artifact route split", maxsplit=1)[1]
    wave_3_section = wave_3_section.split("### Wave 4:", maxsplit=1)[0]
    active_section = text.split("## Candidates", maxsplit=1)[1].split(
        "## Retired Candidates",
        maxsplit=1,
    )[0]

    assert "`DB-imported synthetic analysis projection bundles`" in wave_3_section
    assert "`DB-imported synthetic analysis projection bundles`" in active_section
    assert "not live runtime authority" in active_section
    assert "not returned by `/api/analysis-runs` by default" in active_section
    assert "explicit bundle override" in active_section
    assert "`backend/tests/test_analysis_runtime_bundle_default.py`" in active_section
    assert "`backend/tests/test_analysis_artifact_importer.py`" in active_section


def test_validation_log_wave_points_to_bridge_retirement_map():
    text = DOC_PATH.read_text(encoding="utf-8")
    wave_4_section = text.split("### Wave 4: ValidationLog bridge retirement", maxsplit=1)[1]
    wave_4_section = wave_4_section.split("### Wave 5:", maxsplit=1)[0]

    assert "direct link storage started; do not delete yet" in wave_4_section
    assert "`ReviewRuntimeContextService` now owns accepted-emission and" in wave_4_section
    assert "prefers `SubmissionAnalysisQueueLink`" in wave_4_section
    assert "X-resolution material tasks store packet input snapshots" in wave_4_section
    assert "canonical governance review queue route returns the bridge-free read view" in wave_4_section
    assert "projection-level legacy flat adapter is fixture/compatibility-only" in wave_4_section
    assert "governance route still returns the legacy flat response" not in wave_4_section
    assert "`docs/architecture/validation-log-bridge-retirement.md`" in wave_4_section
    assert "`docs/architecture/review-runtime-context.md`" in wave_4_section
    assert "`docs/architecture/review-queue-projection-contract.md`" in wave_4_section
    assert "`docs/superpowers/plans/2026-06-03-review-trace-identity-contract.md`" in wave_4_section
    assert "committed payload trace identity no longer depends on `validation_log_ids`" in wave_4_section
    assert "review queue and X-resolution read direct runtime" in wave_4_section
