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
