import pytest
from sqlalchemy.exc import OperationalError

from services import schema_bootstrap_service as service


def test_legacy_mode_preserves_create_all_sync_schema_and_triggers(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", lambda: calls.append("triggers"))

    assert service.run_schema_bootstrap(mode="legacy", retries=1, retry_delay_seconds=0) is True
    assert calls == ["legacy", "triggers"]


def test_migrations_mode_runs_alembic_then_triggers(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", lambda: calls.append("triggers"))

    assert service.run_schema_bootstrap(mode="migrations", retries=1, retry_delay_seconds=0) is True
    assert calls == ["migrations", "triggers"]


def test_skip_mode_does_not_touch_schema_or_triggers(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", lambda: calls.append("triggers"))

    assert service.run_schema_bootstrap(mode="skip", retries=1, retry_delay_seconds=0) is True
    assert calls == []


def test_env_mode_is_normalized(monkeypatch):
    calls = []
    monkeypatch.setenv("SCHEMA_BOOTSTRAP_MODE", " migration ")
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", lambda: calls.append("triggers"))

    assert service.run_schema_bootstrap(retries=1, retry_delay_seconds=0) is True
    assert calls == ["migrations", "triggers"]


def test_invalid_mode_is_rejected():
    with pytest.raises(ValueError, match="Unsupported schema bootstrap mode"):
        service.run_schema_bootstrap(mode="surprise", retries=1, retry_delay_seconds=0)


def test_operational_errors_retry_then_report_failure(monkeypatch):
    calls = []

    def fail_legacy():
        calls.append("legacy")
        raise OperationalError("statement", {}, Exception("database unavailable"))

    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", fail_legacy)
    monkeypatch.setattr(service, "init_triggers", lambda: calls.append("triggers"))
    monkeypatch.setattr(service.time, "sleep", lambda seconds: calls.append(f"sleep:{seconds}"))

    assert service.run_schema_bootstrap(mode="legacy", retries=2, retry_delay_seconds=0) is False
    assert calls == ["legacy", "sleep:0", "legacy"]
