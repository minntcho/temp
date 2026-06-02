# Schema Bootstrap Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an explicit startup schema bootstrap mode so deployments can opt into Alembic migrations without removing legacy startup compatibility yet.

**Architecture:** Move startup schema initialization out of `backend/main.py` into a focused service. Default `SCHEMA_BOOTSTRAP_MODE=legacy` preserves current `Base.metadata.create_all()`, `sync_schema()`, and trigger initialization behavior. Opt-in `SCHEMA_BOOTSTRAP_MODE=migrations` runs `alembic upgrade head` and then trigger initialization; `SCHEMA_BOOTSTRAP_MODE=skip` performs no schema or trigger writes for environments that run migrations out-of-process.

**Tech Stack:** FastAPI startup hook, SQLAlchemy, Alembic, pytest, environment-variable driven deployment policy.

---

## File Structure

- Create `backend/services/schema_bootstrap_service.py`: owns startup schema bootstrap mode dispatch, retry behavior, and Alembic upgrade runner.
- Create `backend/tests/test_schema_bootstrap_service.py`: tests mode dispatch without touching a real database.
- Modify `backend/main.py`: calls `run_schema_bootstrap()` from the new service.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: documents `SCHEMA_BOOTSTRAP_MODE=legacy|migrations|skip`.

### Task 1: Bootstrap Mode Tests

**Files:**
- Create: `backend/tests/test_schema_bootstrap_service.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run the tests and verify they fail**

Run: `$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_schema_bootstrap_service.py -q`

Expected: FAIL because `services.schema_bootstrap_service` does not exist.

### Task 2: Startup Bootstrap Service

**Files:**
- Create: `backend/services/schema_bootstrap_service.py`
- Modify: `backend/main.py`

- [ ] **Step 1: Create the service**

```python
from __future__ import annotations

import os
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.exc import OperationalError

from database.connection import Base, engine, init_triggers


SCHEMA_BOOTSTRAP_MODE_ENV = "SCHEMA_BOOTSTRAP_MODE"
DEFAULT_SCHEMA_BOOTSTRAP_MODE = "legacy"


def normalize_schema_bootstrap_mode(mode: str | None) -> str:
    normalized = (mode or DEFAULT_SCHEMA_BOOTSTRAP_MODE).strip().lower()
    if normalized == "migration":
        return "migrations"
    if normalized in {"legacy", "migrations", "skip"}:
        return normalized
    raise ValueError(f"Unsupported schema bootstrap mode: {mode}")


def get_schema_bootstrap_mode() -> str:
    return normalize_schema_bootstrap_mode(os.getenv(SCHEMA_BOOTSTRAP_MODE_ENV))


def run_legacy_schema_bootstrap() -> None:
    Base.metadata.create_all(bind=engine)
    from services.seeder import sync_schema

    sync_schema()


def run_alembic_upgrade_head() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    config = Config(str(repo_root / "alembic.ini"))
    command.upgrade(config, "head")


def run_schema_bootstrap(
    *,
    mode: str | None = None,
    retries: int = 5,
    retry_delay_seconds: int = 5,
) -> bool:
    selected_mode = normalize_schema_bootstrap_mode(mode) if mode is not None else get_schema_bootstrap_mode()
    if selected_mode == "skip":
        print("[INFO] Schema bootstrap skipped by SCHEMA_BOOTSTRAP_MODE=skip.")
        return True

    attempts_remaining = retries
    while attempts_remaining > 0:
        try:
            if selected_mode == "legacy":
                run_legacy_schema_bootstrap()
            elif selected_mode == "migrations":
                run_alembic_upgrade_head()

            init_triggers()
            print(f"[INFO] Schema bootstrap completed with mode={selected_mode}.")
            return True
        except OperationalError as exc:
            attempts_remaining -= 1
            if attempts_remaining == 0:
                break
            attempt_number = retries - attempts_remaining
            print(
                "[WARN] Database not ready yet... "
                f"retrying ({attempt_number}/{retries}). Error: {exc}"
            )
            time.sleep(retry_delay_seconds)

    print("[ERROR] Database schema bootstrap failed after multiple retries. Service might be unstable.")
    return False
```

- [ ] **Step 2: Wire FastAPI startup**

Update `backend/main.py` so the startup hook imports and calls only `run_schema_bootstrap()`:

```python
from services.schema_bootstrap_service import run_schema_bootstrap


@app.on_event("startup")
def on_startup():
    run_schema_bootstrap()
```

- [ ] **Step 3: Run targeted tests**

Run: `$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_schema_bootstrap_service.py -q`

Expected: PASS.

### Task 3: Document The Mode

**Files:**
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Document the deployment policy**

Add this mode summary near the schema migration control-plane section:

```text
SCHEMA_BOOTSTRAP_MODE=legacy preserves the existing startup create_all/sync_schema path.
SCHEMA_BOOTSTRAP_MODE=migrations runs alembic upgrade head and then initializes triggers.
SCHEMA_BOOTSTRAP_MODE=skip is for environments that run migrations and trigger setup outside the app process.
```

### Task 4: Verification And PR

**Files:**
- All changed files

- [ ] **Step 1: Run targeted verification**

Run: `$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_schema_bootstrap_service.py backend/tests/test_alembic_baseline.py -q`

Expected: PASS.

- [ ] **Step 2: Run backend verification**

Run: `$env:PYTHONPATH='backend;.'; python -m pytest backend/tests -q`

Expected: PASS.

- [ ] **Step 3: Inspect diff**

Run: `git diff --stat` and `git diff --check`

Expected: new service/test/plan plus narrow `main.py` and docs changes; no whitespace errors.

- [ ] **Step 4: Commit**

```bash
git add backend/services/schema_bootstrap_service.py backend/tests/test_schema_bootstrap_service.py backend/main.py docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-schema-bootstrap-mode.md
git commit -m "feat: add schema bootstrap mode"
```

- [ ] **Step 5: Push and open draft PR**

Push branch `codex/schema-bootstrap-mode` and open a draft PR against `main`.
