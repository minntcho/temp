from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]

# review_queue_service.py owns ReviewQueueService.from_validation_log(); this
# allowlist is for other non-test backend callers of that bridge projection API.
ALLOWED_VALIDATION_LOG_BRIDGE_CONSUMERS = {
    "backend/services/x_resolution_service.py",
}


def test_validation_log_bridge_projection_has_explicit_consumer_allowlist():
    offenders = []
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith("backend/tests/"):
            continue
        text = path.read_text(encoding="utf-8")
        if "ReviewQueueService.from_validation_log(" not in text:
            continue
        if rel_path not in ALLOWED_VALIDATION_LOG_BRIDGE_CONSUMERS:
            offenders.append(rel_path)

    assert offenders == []


def test_analysis_runtime_route_module_does_not_import_artifact_replay_service():
    text = (REPO_ROOT / "backend" / "routes" / "analysis_runs.py").read_text(encoding="utf-8")

    assert "services.analysis_artifact_service" not in text
    assert "AnalysisArtifactService" not in text
    assert "replay_router" not in text
    assert "/api/replay/analysis-runs" not in text


def test_analysis_replay_route_module_owns_artifact_replay_surface():
    text = (REPO_ROOT / "backend" / "routes" / "analysis_replay.py").read_text(encoding="utf-8")

    assert 'APIRouter(prefix="/api/replay/analysis-runs"' in text
    assert "services.analysis_artifact_service" in text
    assert "AnalysisArtifactService" in text


def test_audit_log_model_is_retired_from_runtime_metadata():
    models_text = (REPO_ROOT / "backend" / "database" / "models.py").read_text(encoding="utf-8")
    governance_text = (REPO_ROOT / "backend" / "services" / "governance_service.py").read_text(encoding="utf-8")

    assert "class AuditLog" not in models_text
    assert 'relationship("AuditLog"' not in models_text
    assert "AuditLog" not in governance_text
