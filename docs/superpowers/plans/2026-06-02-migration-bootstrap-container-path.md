# Migration Bootstrap Container Path Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `SCHEMA_BOOTSTRAP_MODE=migrations` resolve Alembic config and migration scripts inside the backend Docker image.

**Architecture:** Keep the repository-root `alembic.ini` for root-level tooling, but add a backend-local `backend/alembic.ini` that is copied by the existing `backend/Dockerfile` build context. `schema_bootstrap_service` builds its Alembic `Config` from the backend app root and overrides `script_location`/`prepend_sys_path` to absolute backend-image-safe paths.

**Tech Stack:** FastAPI backend, Alembic, pytest, Docker build context `./backend`.

---

## File Structure

- Modify `backend/services/schema_bootstrap_service.py`: add backend app-root and Alembic config builders, then use them in `run_alembic_upgrade_head()`.
- Add `backend/alembic.ini`: backend-image-local Alembic config copied by `backend/Dockerfile`.
- Modify `backend/tests/test_schema_bootstrap_service.py`: add regression tests for container-style app-root config resolution.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: document that migration startup uses backend-local config in container images.

## Tasks

### Task 1: RED Test

**Files:**
- Modify: `backend/tests/test_schema_bootstrap_service.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend; $env:PYTHONPATH='.;..'; pytest tests/test_schema_bootstrap_service.py -q`

Expected: FAIL because `get_backend_app_root()` and `build_alembic_config()` do not exist yet.

### Task 2: GREEN Implementation

**Files:**
- Modify: `backend/services/schema_bootstrap_service.py`
- Add: `backend/alembic.ini`

- [ ] **Step 1: Add backend-local config**

```ini
[alembic]
script_location = alembic
prepend_sys_path = .
path_separator = os
```

- [ ] **Step 2: Add app-root config builder**

```python
def get_backend_app_root(current_file: Path | None = None) -> Path:
    service_file = (current_file or Path(__file__)).resolve()
    return service_file.parents[1]


def build_alembic_config(*, app_root: Path | None = None) -> Config:
    root = app_root or get_backend_app_root()
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    config.set_main_option("prepend_sys_path", str(root))
    return config
```

- [ ] **Step 3: Run test to verify it passes**

Run: `cd backend; $env:PYTHONPATH='.;..'; pytest tests/test_schema_bootstrap_service.py -q`

Expected: PASS.

### Task 3: Validation

**Files:**
- Modified files from Tasks 1-2.

- [ ] **Step 1: Run backend checks**

Run:

```powershell
$env:PYTHONPATH='backend;.'
pytest backend/tests/test_schema_bootstrap_service.py backend/tests/test_alembic_baseline.py -q
pytest backend/tests -q
```

Expected: all commands exit `0`.

### Task 4: Publish PR

**Files:**
- Modified files from Tasks 1-3.

- [ ] **Step 1: Inspect diff**

Run: `git status -sb; git diff --stat; git diff --check`

- [ ] **Step 2: Commit**

```powershell
git add backend/alembic.ini backend/services/schema_bootstrap_service.py backend/tests/test_schema_bootstrap_service.py docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-migration-bootstrap-container-path.md
git commit -m "fix migration bootstrap container path"
```

- [ ] **Step 3: Push and open draft PR**

```powershell
git push -u origin codex/fix-migration-bootstrap-container-path
```

Create a draft PR titled `fix migration bootstrap container path`.
