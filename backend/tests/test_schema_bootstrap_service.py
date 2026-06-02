from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError

from services import schema_bootstrap_service as service


def record_trigger_call(calls):
    def record(*, fail_on_error=False):
        calls.append(f"triggers:{fail_on_error}")
        return True

    return record


def test_backend_app_root_matches_container_layout():
    assert service.get_backend_app_root(Path("/app/services/schema_bootstrap_service.py")) == Path("/app")


def test_build_alembic_config_uses_backend_local_paths(tmp_path):
    app_root = tmp_path / "app"
    (app_root / "alembic").mkdir(parents=True)
    (app_root / "alembic.ini").write_text("[alembic]\nscript_location = alembic\n", encoding="utf-8")

    config = service.build_alembic_config(app_root=app_root)

    assert Path(config.config_file_name) == app_root / "alembic.ini"
    assert config.get_main_option("script_location") == str(app_root / "alembic")
    assert config.get_main_option("prepend_sys_path") == str(app_root)


def test_run_alembic_upgrade_head_uses_backend_local_config(monkeypatch, tmp_path):
    app_root = tmp_path / "app"
    (app_root / "alembic").mkdir(parents=True)
    (app_root / "alembic.ini").write_text("[alembic]\nscript_location = alembic\n", encoding="utf-8")
    captured = {}

    def fake_upgrade(config, revision):
        captured["config_file_name"] = config.config_file_name
        captured["script_location"] = config.get_main_option("script_location")
        captured["prepend_sys_path"] = config.get_main_option("prepend_sys_path")
        captured["revision"] = revision

    monkeypatch.setattr(service, "get_backend_app_root", lambda: app_root)
    monkeypatch.setattr(service.command, "upgrade", fake_upgrade)

    service.run_alembic_upgrade_head()

    assert Path(captured["config_file_name"]) == app_root / "alembic.ini"
    assert captured["script_location"] == str(app_root / "alembic")
    assert captured["prepend_sys_path"] == str(app_root)
    assert captured["revision"] == "head"


def test_legacy_mode_preserves_create_all_sync_schema_and_triggers(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", record_trigger_call(calls))

    assert service.run_schema_bootstrap(mode="legacy", retries=1, retry_delay_seconds=0) is True
    assert calls == ["legacy", "triggers:False"]


def test_migrations_mode_runs_alembic_then_triggers(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", record_trigger_call(calls))

    assert service.run_schema_bootstrap(mode="migrations", retries=1, retry_delay_seconds=0) is True
    assert calls == ["migrations", "triggers:True"]


def test_skip_mode_does_not_touch_schema_or_triggers(monkeypatch):
    calls = []
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", record_trigger_call(calls))

    assert service.run_schema_bootstrap(mode="skip", retries=1, retry_delay_seconds=0) is True
    assert calls == []


def test_env_mode_is_normalized(monkeypatch):
    calls = []
    monkeypatch.setenv("SCHEMA_BOOTSTRAP_MODE", " migration ")
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", record_trigger_call(calls))

    assert service.run_schema_bootstrap(retries=1, retry_delay_seconds=0) is True
    assert calls == ["migrations", "triggers:True"]


def test_no_env_defaults_to_migrations(monkeypatch):
    calls = []
    monkeypatch.delenv("SCHEMA_BOOTSTRAP_MODE", raising=False)
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", record_trigger_call(calls))

    assert service.get_schema_bootstrap_mode() == "migrations"
    assert service.run_schema_bootstrap(retries=1, retry_delay_seconds=0) is True
    assert calls == ["migrations", "triggers:True"]


def test_invalid_mode_is_rejected():
    with pytest.raises(ValueError, match="Unsupported schema bootstrap mode"):
        service.run_schema_bootstrap(mode="surprise", retries=1, retry_delay_seconds=0)


def test_operational_errors_retry_then_report_failure(monkeypatch):
    calls = []

    def fail_legacy():
        calls.append("legacy")
        raise OperationalError("statement", {}, Exception("database unavailable"))

    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", fail_legacy)
    monkeypatch.setattr(service, "init_triggers", record_trigger_call(calls))
    monkeypatch.setattr(service.time, "sleep", lambda seconds: calls.append(f"sleep:{seconds}"))

    assert service.run_schema_bootstrap(mode="legacy", retries=2, retry_delay_seconds=0) is False
    assert calls == ["legacy", "sleep:0", "legacy"]


def test_migrations_mode_fails_when_trigger_initialization_fails(monkeypatch):
    calls = []

    def fail_triggers(*, fail_on_error=False):
        calls.append(f"triggers:{fail_on_error}")
        if fail_on_error:
            raise RuntimeError("trigger install failed")
        return False

    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", fail_triggers)

    with pytest.raises(RuntimeError, match="trigger install failed"):
        service.run_schema_bootstrap(mode="migrations", retries=1, retry_delay_seconds=0)

    assert calls == ["migrations", "triggers:True"]


def test_legacy_mode_continues_when_trigger_initialization_warns(monkeypatch):
    calls = []

    def warn_triggers(*, fail_on_error=False):
        calls.append(f"triggers:{fail_on_error}")
        return False

    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", warn_triggers)

    assert service.run_schema_bootstrap(mode="legacy", retries=1, retry_delay_seconds=0) is True
    assert calls == ["legacy", "triggers:False"]
