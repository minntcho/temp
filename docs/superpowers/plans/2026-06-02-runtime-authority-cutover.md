# Runtime Authority Cutover Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make DB-backed runtime authority the default, contain bridge state, clarify trigger/bootstrap source of truth, and register deletion candidates before policy-catalog work resumes.

**Architecture:** Execute this as five independently reviewable PRs. Each PR flips or constrains one authority boundary, adds a negative test before code changes, and leaves compatibility paths explicitly opt-in. Policy catalog and DecisionReceipt work starts only after these cutover guardrails are green.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, pytest, MySQL trigger bootstrap, Next.js source-boundary checks, Markdown architecture docs.

---

## Scope And Order

Do not combine these PRs. The risk in this phase is not missing code; the risk is changing multiple runtime defaults at once and then being unable to name the broken boundary.

1. PR6: analysis runtime default cutover.
2. PR7: bridge containment audit.
3. PR8a: WORM trigger bootstrap source-of-truth cleanup.
4. PR8b: schema bootstrap default migrations.
5. PR9: deletion candidates registry.

Stop before policy catalog work until PR6 through PR9 are merged or deliberately rejected.

## File Structure

- Modify `backend/routes/analysis_runs.py`: default analysis read/write authority to DB runtime; keep artifact access as explicit legacy/replay mode.
- Modify `backend/tests/test_analysis_artifact_service.py`: add no-env default route tests and update artifact-mode tests to opt into legacy mode explicitly.
- Create `backend/tests/test_runtime_authority_boundaries.py`: source-boundary tests for ValidationLog bridge consumers.
- Modify `backend/tests/test_governance_analysis_events.py`: add runtime-vs-bridge projection regression tests for governance review queue output.
- Create `backend/database/worm_triggers.py`: single Python source of truth for installed WORM trigger definitions.
- Modify `backend/database/connection.py`: make `init_triggers()` install the shared trigger definitions and expose fail-open vs fail-closed behavior.
- Modify `backend/services/schema_bootstrap_service.py`: make migrations-mode trigger bootstrap fail closed once trigger installation has an explicit return path.
- Modify `backend/tests/test_schema_bootstrap_service.py`: cover trigger fail-closed semantics and migration default flip.
- Create `backend/tests/test_worm_trigger_service.py`: verify installed trigger definitions and `init_triggers()` error policy without a live MySQL database.
- Create `docs/architecture/runtime-authority-deletion-candidates.md`: registry of legacy/demo/bridge paths, keep reasons, and delete conditions.
- Create `backend/tests/test_runtime_authority_deletion_candidates_doc.py`: keep the deletion-candidate registry from omitting known legacy paths.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: record cutover status and update the later PR sequence.
- Modify `docs/architecture/authority-contracts.md`: update the WORM trigger note after PR8a.

## Guardrails

- No PR in this plan may introduce new policy catalogs, rollup FSM externalization, DecisionReceipt records, or UI feature surfaces.
- Artifact-backed analysis remains available only as explicit legacy/replay/test access.
- `ValidationLog.status` remains bridge state. Runtime review status is projected from analysis review events.
- `SCHEMA_BOOTSTRAP_MODE=legacy` remains available until PR8b, then becomes explicit opt-in.
- `backend/database/triggers.sql` is not loaded during startup in this plan. PR8a chooses Python trigger definitions as the installed source of truth and PR9 registers the SQL file as a deletion candidate.

---

### Task 1: PR6 - Default Analysis Access To Runtime DB

**Files:**
- Modify: `backend/routes/analysis_runs.py`
- Modify: `backend/tests/test_analysis_artifact_service.py`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add a helper that clears analysis authority environment variables**

Append this helper near the existing helpers in `backend/tests/test_analysis_artifact_service.py`:

```python
def clear_analysis_authority_env(monkeypatch):
    monkeypatch.delenv("ANALYSIS_ACCESS_MODE", raising=False)
    monkeypatch.delenv("ANALYSIS_READ_SOURCE", raising=False)
    monkeypatch.delenv("ANALYSIS_ARTIFACT_WRITE_MODE", raising=False)
    monkeypatch.delenv("ANALYSIS_DB_BUNDLE_ID", raising=False)
```

- [ ] **Step 2: Add a failing unit test for the no-env default**

Add this test in `backend/tests/test_analysis_artifact_service.py` near the existing runtime access-mode tests:

```python
def test_analysis_source_defaults_to_runtime_db(monkeypatch):
    clear_analysis_authority_env(monkeypatch)

    assert analysis_runs_route.get_analysis_source() == "db"
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_analysis_artifact_service.py::test_analysis_source_defaults_to_runtime_db -q
```

Expected: FAIL because `get_analysis_source()` currently defaults to `artifact`.

- [ ] **Step 3: Add a failing read-route test for DB default**

Add this test in `backend/tests/test_analysis_artifact_service.py` after `test_analysis_run_read_routes_can_select_db_projection`:

```python
def test_analysis_run_read_routes_default_to_db_projection(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        clear_analysis_authority_env(monkeypatch)
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        app.dependency_overrides[get_analysis_artifact_service] = fail_if_artifact_service_is_used
        client = TestClient(app)

        response = client.get("/api/analysis-runs")

        assert response.status_code == 200
        assert [row["analysis_run_id"] for row in response.json()["items"]] == ["AR-0001", "AR-0002"]
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_analysis_artifact_service.py::test_analysis_run_read_routes_default_to_db_projection -q
```

Expected: FAIL because the default path attempts to use the artifact service.

- [ ] **Step 4: Add a failing write-route test for DB default**

Add this test in `backend/tests/test_analysis_artifact_service.py` after `test_analysis_run_write_routes_can_select_db_projection`:

```python
def test_analysis_run_write_routes_default_to_db_projection(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        clear_analysis_authority_env(monkeypatch)
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = fake_tier0_user
        app.dependency_overrides[get_analysis_artifact_service] = fail_if_artifact_service_is_used
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/review-events",
            json={
                "reviewer_id": "payload-user@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        assert response.status_code == 201
        created = response.json()
        assert created["review_event_id"] == "REV-0001"
        assert created["reviewer_id"] == "admin@local"
        assert session.query(AnalysisReviewEvent).filter_by(review_event_id="REV-0001").one()
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_analysis_artifact_service.py::test_analysis_run_write_routes_default_to_db_projection -q
```

Expected: FAIL because the default path attempts to use the artifact service.

- [ ] **Step 5: Make artifact tests opt into legacy mode**

In `backend/tests/test_analysis_artifact_service.py`, add `ANALYSIS_ACCESS_MODE=legacy` to tests that intentionally use artifact source:

```python
monkeypatch.setenv("ANALYSIS_ACCESS_MODE", "legacy")
monkeypatch.setenv("ANALYSIS_READ_SOURCE", "artifact")
```

Apply this to:

```text
test_artifact_source_does_not_act_as_live_runtime_authority
test_artifact_source_allows_explicit_test_write_mode
```

Do not change:

```text
test_runtime_access_mode_does_not_allow_artifact_read_source
test_runtime_access_mode_does_not_allow_artifact_write_source
```

Those two tests must keep `ANALYSIS_ACCESS_MODE=runtime` and `ANALYSIS_READ_SOURCE=artifact`.

- [ ] **Step 6: Change the default analysis source**

In `backend/routes/analysis_runs.py`, replace `get_analysis_source()` with:

```python
def get_analysis_source() -> str:
    read_source = os.getenv(ANALYSIS_READ_SOURCE_ENV, "db").strip().lower()
    access_mode = os.getenv(ANALYSIS_ACCESS_MODE_ENV, "runtime").strip().lower()
    if access_mode == "runtime" and read_source in {"artifact", "artifacts"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Runtime analysis access mode requires ANALYSIS_READ_SOURCE=db",
        )
    return read_source
```

- [ ] **Step 7: Update runtime transition documentation**

In `docs/architecture/runtime-authority-transition-plan.md`, update the artifact API split section to state:

````markdown
Current cutover behavior:

```text
ANALYSIS_ACCESS_MODE=runtime
ANALYSIS_READ_SOURCE=db
```

No-env runtime analysis access is DB-backed. Artifact-backed analysis access remains available only when both conditions are explicit:

```text
ANALYSIS_ACCESS_MODE=legacy
ANALYSIS_READ_SOURCE=artifact
```

Artifact writes still require:

```text
ANALYSIS_ARTIFACT_WRITE_MODE=replay|test
```
````

- [ ] **Step 8: Verify PR6**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_analysis_artifact_service.py -q
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_analysis_db_service.py backend/tests/test_pcf_analysis_runtime.py -q
```

Expected: all tests pass.

- [ ] **Step 9: Commit PR6**

```powershell
git add backend/routes/analysis_runs.py backend/tests/test_analysis_artifact_service.py docs/architecture/runtime-authority-transition-plan.md
git commit -m "feat: default analysis access to runtime db"
```

Suggested PR title:

```text
[codex] default analysis access to runtime db
```

---

### Task 2: PR7 - Bridge Containment Audit

**Files:**
- Create: `backend/tests/test_runtime_authority_boundaries.py`
- Modify: `backend/tests/test_governance_analysis_events.py`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add a source-boundary test for ValidationLog bridge consumers**

Create `backend/tests/test_runtime_authority_boundaries.py`:

```python
from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]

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
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_runtime_authority_boundaries.py -q
```

Expected: PASS if the current only direct consumer is `x_resolution_service.py`; FAIL if a new unlabeled bridge consumer already exists.

- [ ] **Step 2: Add a governance route regression for bridge-vs-runtime labels**

Add this test after `test_governance_review_queue_labels_validation_log_status_as_bridge_state` in `backend/tests/test_governance_analysis_events.py`:

```python
def test_governance_review_queue_keeps_closed_bridge_status_separate_from_runtime_review_status():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    validation_log = session.query(ValidationLog).filter_by(queue_item_id="RQ-0001").one()
    validation_log.status = "CLOSED"
    session.commit()

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get("/api/governance/review-queue")

    assert response.status_code == 200
    item = next(row for row in response.json()["items"] if row["queue_item_id"] == "RQ-0001")
    assert item["queue_status"] == "CLOSED"
    assert item["bridge_status"] == "CLOSED"
    assert item["bridge_status_source"] == "validation_log"
    assert item["review_status"] == "HUMAN_CONFIRMED"
    assert item["resolution_status"] == "RESOLVED"
    assert item["runtime_status_source"] == "analysis_review_event_projection"
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_governance_analysis_events.py::test_governance_review_queue_keeps_closed_bridge_status_separate_from_runtime_review_status -q
```

Expected: PASS if the current route already labels bridge and runtime status correctly.

- [ ] **Step 3: Document the bridge allowlist**

In `docs/architecture/runtime-authority-transition-plan.md`, add this under the ValidationLog section:

```markdown
Current allowed direct bridge projection consumers:

| Consumer | Reason | Delete condition |
|---|---|---|
| `backend/services/review_queue_service.py` | Owns the bridge-to-route projection and labels `bridge_status_source=validation_log`. | Delete when governance review queue reads direct runtime associations. |
| `backend/services/x_resolution_service.py` | Legacy X-resolution packet still derives raw candidate context from `ValidationLog.rfi_template_draft`. | Delete when X-resolution task creation reads runtime queue item snapshots directly. |

New runtime authority consumers must not call `ReviewQueueService.from_validation_log()` directly.
```

- [ ] **Step 4: Verify PR7**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_runtime_authority_boundaries.py backend/tests/test_governance_analysis_events.py -q
```

Expected: all tests pass.

- [ ] **Step 5: Commit PR7**

```powershell
git add backend/tests/test_runtime_authority_boundaries.py backend/tests/test_governance_analysis_events.py docs/architecture/runtime-authority-transition-plan.md
git commit -m "test: enforce validation log bridge boundaries"
```

Suggested PR title:

```text
[codex] enforce validation log bridge boundaries
```

---

### Task 3: PR8a - WORM Trigger Bootstrap Source Of Truth

**Files:**
- Create: `backend/database/worm_triggers.py`
- Create: `backend/tests/test_worm_trigger_service.py`
- Modify: `backend/database/connection.py`
- Modify: `backend/services/schema_bootstrap_service.py`
- Modify: `backend/tests/test_schema_bootstrap_service.py`
- Modify: `docs/architecture/authority-contracts.md`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add failing tests for the installed trigger set**

Create `backend/tests/test_worm_trigger_service.py`:

```python
from __future__ import annotations

import pytest

from database import connection
from database import worm_triggers


class RecordingConnection:
    def __init__(self):
        self.statements = []

    def execute(self, statement):
        self.statements.append(str(statement))


class RecordingBegin:
    def __init__(self, recorder):
        self.recorder = recorder

    def __enter__(self):
        return self.recorder

    def __exit__(self, exc_type, exc, traceback):
        return False


class RecordingEngine:
    def __init__(self):
        self.connection = RecordingConnection()

    def begin(self):
        return RecordingBegin(self.connection)


def test_install_worm_triggers_installs_submissions_activity_and_audit_trail_triggers():
    engine = RecordingEngine()

    worm_triggers.install_worm_triggers(engine)

    statements = engine.connection.statements
    assert any("DROP TRIGGER IF EXISTS before_submission_update" in statement for statement in statements)
    assert any("DROP TRIGGER IF EXISTS before_submission_delete" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_submissions_block_update" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_submissions_block_delete" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_activity_block_update" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_activity_block_delete" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_audit_block_update" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_audit_block_delete" in statement for statement in statements)


def test_init_triggers_warns_and_returns_false_by_default(monkeypatch):
    def fail_install(engine):
        raise RuntimeError("trigger install failed")

    monkeypatch.setattr(connection, "install_worm_triggers", fail_install)

    assert connection.init_triggers() is False


def test_init_triggers_can_fail_closed(monkeypatch):
    def fail_install(engine):
        raise RuntimeError("trigger install failed")

    monkeypatch.setattr(connection, "install_worm_triggers", fail_install)

    with pytest.raises(RuntimeError, match="trigger install failed"):
        connection.init_triggers(fail_on_error=True)
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_worm_trigger_service.py -q
```

Expected: FAIL because `database.worm_triggers` does not exist and `init_triggers()` has no `fail_on_error` parameter.

- [ ] **Step 2: Add the WORM trigger definition module**

Create `backend/database/worm_triggers.py`:

```python
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Engine


@dataclass(frozen=True)
class WormTrigger:
    name: str
    legacy_names: tuple[str, ...]
    create_sql: str


WORM_TRIGGERS: tuple[WormTrigger, ...] = (
    WormTrigger(
        name="trg_submissions_block_update",
        legacy_names=("before_submission_update",),
        create_sql="""
CREATE TRIGGER trg_submissions_block_update
BEFORE UPDATE ON submissions
FOR EACH ROW
BEGIN
    IF OLD.workflow_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: ACCEPTED submission cannot be modified.';
    END IF;
END
""",
    ),
    WormTrigger(
        name="trg_submissions_block_delete",
        legacy_names=("before_submission_delete",),
        create_sql="""
CREATE TRIGGER trg_submissions_block_delete
BEFORE DELETE ON submissions
FOR EACH ROW
BEGIN
    IF OLD.workflow_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: ACCEPTED submission cannot be deleted.';
    END IF;
END
""",
    ),
    WormTrigger(
        name="trg_activity_block_update",
        legacy_names=(),
        create_sql="""
CREATE TRIGGER trg_activity_block_update
BEFORE UPDATE ON activity_data
FOR EACH ROW
BEGIN
    DECLARE parent_status VARCHAR(20);
    SELECT workflow_status INTO parent_status
        FROM submissions WHERE sub_id = OLD.sub_id;
    IF parent_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: activity_data of ACCEPTED submission is immutable.';
    END IF;
END
""",
    ),
    WormTrigger(
        name="trg_activity_block_delete",
        legacy_names=(),
        create_sql="""
CREATE TRIGGER trg_activity_block_delete
BEFORE DELETE ON activity_data
FOR EACH ROW
BEGIN
    DECLARE parent_status VARCHAR(20);
    SELECT workflow_status INTO parent_status
        FROM submissions WHERE sub_id = OLD.sub_id;
    IF parent_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: activity_data of ACCEPTED submission cannot be deleted.';
    END IF;
END
""",
    ),
    WormTrigger(
        name="trg_audit_block_update",
        legacy_names=(),
        create_sql="""
CREATE TRIGGER trg_audit_block_update
BEFORE UPDATE ON audit_trail
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'WORM violation: audit_trail records are append-only.';
END
""",
    ),
    WormTrigger(
        name="trg_audit_block_delete",
        legacy_names=(),
        create_sql="""
CREATE TRIGGER trg_audit_block_delete
BEFORE DELETE ON audit_trail
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'WORM violation: audit_trail records cannot be deleted.';
END
""",
    ),
)


def install_worm_triggers(engine: Engine) -> None:
    with engine.begin() as conn:
        for trigger in WORM_TRIGGERS:
            for trigger_name in (*trigger.legacy_names, trigger.name):
                conn.execute(text(f"DROP TRIGGER IF EXISTS {trigger_name};"))
            conn.execute(text(trigger.create_sql))
```

- [ ] **Step 3: Replace inline trigger installation**

In `backend/database/connection.py`, add this import:

```python
from database.worm_triggers import install_worm_triggers
```

Replace `init_triggers()` with:

```python
def init_triggers(*, fail_on_error: bool = False) -> bool:
    """
    Install WORM trigger defense for accepted submissions, accepted activity rows,
    and audit trail append-only records.
    """
    try:
        install_worm_triggers(engine)
        print("[INFO] WORM triggers initialized.")
        return True
    except Exception as exc:
        print(f"[ERROR] Trigger initialization failed: {exc}")
        if fail_on_error:
            raise
        return False
```

- [ ] **Step 4: Make migrations-mode trigger bootstrap fail closed**

In `backend/services/schema_bootstrap_service.py`, replace:

```python
            init_triggers()
```

with:

```python
            init_triggers(fail_on_error=selected_mode == "migrations")
```

- [ ] **Step 5: Update schema bootstrap tests for trigger fail policy**

In `backend/tests/test_schema_bootstrap_service.py`, replace trigger monkeypatch lambdas with helpers that accept `fail_on_error`.

Use this helper near the top of the file:

```python
def record_trigger_call(calls):
    def record(*, fail_on_error=False):
        calls.append(f"triggers:{fail_on_error}")
        return True

    return record
```

Update the expected calls:

```python
assert calls == ["legacy", "triggers:False"]
assert calls == ["migrations", "triggers:True"]
assert calls == ["migrations", "triggers:True"]
```

Add this test:

```python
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
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_schema_bootstrap_service.py backend/tests/test_worm_trigger_service.py -q
```

Expected: all tests pass after implementation.

- [ ] **Step 6: Update architecture docs for WORM trigger source**

In `docs/architecture/authority-contracts.md`, replace the WORM trigger out-of-scope note with:

```markdown
- **WORM DB triggers.** The installed trigger source is `backend/database/worm_triggers.py`.
  It covers accepted `submissions`, accepted `activity_data` rows, and append-only
  `audit_trail` records. `backend/database/triggers.sql` is no longer the installed
  source and is tracked as a deletion candidate.
```

In `docs/architecture/runtime-authority-transition-plan.md`, add:

```markdown
WORM trigger bootstrap source:

| Source | Role |
|---|---|
| `backend/database/worm_triggers.py` | Installed startup trigger definitions. |
| `backend/database/triggers.sql` | Legacy reference file; not loaded by startup. |

`SCHEMA_BOOTSTRAP_MODE=migrations` fails closed when trigger installation fails.
`SCHEMA_BOOTSTRAP_MODE=legacy` keeps warning compatibility and returns startup control to the app.
```

- [ ] **Step 7: Verify PR8a**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_worm_trigger_service.py backend/tests/test_schema_bootstrap_service.py backend/tests/test_governance_analysis_events.py -q
```

Expected: all tests pass.

- [ ] **Step 8: Commit PR8a**

```powershell
git add backend/database/worm_triggers.py backend/database/connection.py backend/services/schema_bootstrap_service.py backend/tests/test_worm_trigger_service.py backend/tests/test_schema_bootstrap_service.py docs/architecture/authority-contracts.md docs/architecture/runtime-authority-transition-plan.md
git commit -m "feat: centralize worm trigger bootstrap"
```

Suggested PR title:

```text
[codex] centralize worm trigger bootstrap
```

---

### Task 4: PR8b - Default Schema Bootstrap To Migrations

**Files:**
- Modify: `backend/services/schema_bootstrap_service.py`
- Modify: `backend/tests/test_schema_bootstrap_service.py`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add a failing test for no-env schema bootstrap default**

Add this test in `backend/tests/test_schema_bootstrap_service.py`:

```python
def test_no_env_defaults_to_migrations(monkeypatch):
    calls = []
    monkeypatch.delenv("SCHEMA_BOOTSTRAP_MODE", raising=False)
    monkeypatch.setattr(service, "run_legacy_schema_bootstrap", lambda: calls.append("legacy"))
    monkeypatch.setattr(service, "run_alembic_upgrade_head", lambda: calls.append("migrations"))
    monkeypatch.setattr(service, "init_triggers", record_trigger_call(calls))

    assert service.get_schema_bootstrap_mode() == "migrations"
    assert service.run_schema_bootstrap(retries=1, retry_delay_seconds=0) is True
    assert calls == ["migrations", "triggers:True"]
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_schema_bootstrap_service.py::test_no_env_defaults_to_migrations -q
```

Expected: FAIL because `DEFAULT_SCHEMA_BOOTSTRAP_MODE` is currently `legacy`.

- [ ] **Step 2: Flip the schema bootstrap default**

In `backend/services/schema_bootstrap_service.py`, replace:

```python
DEFAULT_SCHEMA_BOOTSTRAP_MODE = "legacy"
```

with:

```python
DEFAULT_SCHEMA_BOOTSTRAP_MODE = "migrations"
```

- [ ] **Step 3: Keep legacy mode explicit**

Confirm these tests still pass and still use explicit `mode="legacy"` or `SCHEMA_BOOTSTRAP_MODE=legacy`:

```text
test_legacy_mode_preserves_create_all_sync_schema_and_triggers
test_operational_errors_retry_then_report_failure
```

If a no-env test expects legacy behavior, rewrite it to pass `mode="legacy"` directly.

- [ ] **Step 4: Update runtime transition documentation**

In `docs/architecture/runtime-authority-transition-plan.md`, update the schema bootstrap section:

````markdown
Current cutover behavior:

```text
SCHEMA_BOOTSTRAP_MODE=migrations
```

No-env startup runs `alembic upgrade head`, then installs WORM triggers. Legacy startup table sync remains available only with:

```text
SCHEMA_BOOTSTRAP_MODE=legacy
```

Environments that run migrations outside the app process use:

```text
SCHEMA_BOOTSTRAP_MODE=skip
```
````

- [ ] **Step 5: Verify PR8b**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_schema_bootstrap_service.py -q
```

Expected: all schema bootstrap tests pass.

Then run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_pcf_analysis_runtime.py backend/tests/test_governance_analysis_events.py -q
```

Expected: runtime analysis and governance tests still pass.

- [ ] **Step 6: Commit PR8b**

```powershell
git add backend/services/schema_bootstrap_service.py backend/tests/test_schema_bootstrap_service.py docs/architecture/runtime-authority-transition-plan.md
git commit -m "feat: default schema bootstrap to migrations"
```

Suggested PR title:

```text
[codex] default schema bootstrap to migrations
```

---

### Task 5: PR9 - Deletion Candidates Registry

**Files:**
- Create: `docs/architecture/runtime-authority-deletion-candidates.md`
- Create: `backend/tests/test_runtime_authority_deletion_candidates_doc.py`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add a failing doc coverage test**

Create `backend/tests/test_runtime_authority_deletion_candidates_doc.py`:

```python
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
```

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_runtime_authority_deletion_candidates_doc.py -q
```

Expected: FAIL because the registry does not exist.

- [ ] **Step 2: Create the deletion-candidate registry**

Create `docs/architecture/runtime-authority-deletion-candidates.md`:

```markdown
# Runtime Authority Deletion Candidates

This registry tracks old paths that remain after runtime authority cutover. A row in this file is not a delete command. It is a named retirement condition with tests that must stay green before deletion.

## Rules

- Keep generator artifact production unless a separate generator contract replaces it.
- Keep replay/demo readers only behind explicit legacy or replay modes.
- Keep bridge objects only while a named consumer still needs them.
- Delete only after the protecting tests listed in the row are green.

## Candidates

| Candidate | Current role | Keep reason | Delete condition | Protecting tests |
|---|---|---|---|---|
| `backend/database/triggers.sql` | Legacy SQL trigger reference file. | Useful as comparison material during PR8a review. | Delete after `backend/database/worm_triggers.py` is merged and deployment docs point to Python trigger bootstrap. | `backend/tests/test_worm_trigger_service.py` |
| `backend/database/connection.py:init_triggers` | Startup compatibility wrapper around installed WORM triggers. | `schema_bootstrap_service` still calls this wrapper. | Inline wrapper can shrink only after trigger bootstrap moves to a deployment-owned migration or explicit startup service. | `backend/tests/test_schema_bootstrap_service.py`, `backend/tests/test_worm_trigger_service.py` |
| `backend/routes/analysis_runs.py:ANALYSIS_READ_SOURCE=artifact` | Explicit legacy/replay analysis access switch. | Needed for generator artifact replay and tests that prove replay state is not live authority. | Delete or move behind a dedicated replay route after runtime DB routes have no artifact fallback consumers. | `backend/tests/test_analysis_artifact_service.py` |
| `backend/services/analysis_artifact_service.py` | Artifact replay reader/writer service. | Preserves generator contract and replay workflows. | Move out of runtime routes when dedicated replay/import/export routes exist. | `backend/tests/test_analysis_artifact_service.py` |
| `backend/services/review_queue_service.py:ValidationLog bridge projection` | Labels bridge state and projects runtime review state for governance review queue. | Governance route still exposes bridge metadata for transition visibility. | Delete bridge projection after governance review queue reads direct runtime associations without `ValidationLog`. | `backend/tests/test_governance_analysis_events.py`, `backend/tests/test_runtime_authority_boundaries.py` |
| `backend/services/x_resolution_service.py:ValidationLog bridge consumer` | Legacy X-resolution packet reads raw candidate context from `ValidationLog.rfi_template_draft`. | X-resolution task creation has not been rewired to runtime queue snapshots. | Delete direct bridge call after X-resolution tasks use runtime queue item snapshots. | `backend/tests/test_runtime_authority_boundaries.py`, `backend/tests/test_x_resolution_routes.py` |
| `database.models.ValidationLog` | Legacy bridge model between submissions and analysis runtime queue items. | Holds submission-to-analysis references during transition. | Delete or rename after `Submission` and analysis runtime objects have direct stable associations and X-resolution no longer depends on bridge payloads. | `backend/tests/test_pcf_analysis_runtime.py`, `backend/tests/test_governance_analysis_events.py` |
| `database.models.AuditLog` | Legacy integrity compatibility log. | Existing code still writes compatibility hash while `AuditTrail` is canonical. | Delete after all integrity verify/read paths and seed data use `AuditTrail` only. | `backend/tests/test_governance_analysis_events.py` |
| `SCHEMA_BOOTSTRAP_MODE=legacy` | Explicit opt-in for startup `create_all()` and `sync_schema()`. | Local or transitional deployments may still need legacy bootstrap while Alembic coverage is audited. | Delete after deployment scripts and CI run migrations out of process or default migrations startup consistently. | `backend/tests/test_schema_bootstrap_service.py` |
```

- [ ] **Step 3: Link the registry from the transition plan**

In `docs/architecture/runtime-authority-transition-plan.md`, add:

```markdown
Deletion and retirement tracking:

Runtime cutover does not mean immediate deletion. The active retirement list lives in `docs/architecture/runtime-authority-deletion-candidates.md`.
```

- [ ] **Step 4: Verify PR9**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_runtime_authority_deletion_candidates_doc.py backend/tests/test_runtime_authority_boundaries.py -q
```

Expected: all tests pass.

- [ ] **Step 5: Commit PR9**

```powershell
git add docs/architecture/runtime-authority-deletion-candidates.md backend/tests/test_runtime_authority_deletion_candidates_doc.py docs/architecture/runtime-authority-transition-plan.md
git commit -m "docs: register runtime authority deletion candidates"
```

Suggested PR title:

```text
[codex] register runtime authority deletion candidates
```

---

## Final Verification After PR9

Run these commands from the repository root:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_analysis_artifact_service.py -q
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_runtime_authority_boundaries.py backend/tests/test_governance_analysis_events.py -q
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_worm_trigger_service.py backend/tests/test_schema_bootstrap_service.py -q
$env:PYTHONPATH='backend;.'; python -m pytest backend/tests/test_runtime_authority_deletion_candidates_doc.py -q
```

Expected: all tests pass.

Then inspect cutover-sensitive defaults:

```powershell
rg -n 'os.getenv\(ANALYSIS_READ_SOURCE_ENV, "db"\)|os.getenv\(ANALYSIS_ACCESS_MODE_ENV, "runtime"\)|DEFAULT_SCHEMA_BOOTSTRAP_MODE = "migrations"|init_triggers\(fail_on_error=selected_mode == "migrations"\)' backend
```

Expected matches:

```text
backend/routes/analysis_runs.py
backend/services/schema_bootstrap_service.py
```

## Next Work After This Plan

After PR6 through PR9 are merged, the next architecture work can resume in this order:

1. Policy catalog for rollup FSM and accepted-emission eligibility.
2. DecisionReceipt or package receipt design.
3. Dedicated artifact replay/import/export API split.
4. Direct association replacing `ValidationLog` bridge usage.

Do not start item 1 until the default runtime authority and schema bootstrap defaults are green.
