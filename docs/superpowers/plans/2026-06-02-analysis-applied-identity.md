# Analysis Applied Identity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent live DB-backed analysis applied-result routes from accepting spoofed `applied_by` identities from request payloads.

**Architecture:** Keep `AnalysisReviewCommandService` as the service-level command boundary and harden the HTTP route boundary for live DB-backed writes. `reviewer_id` is already derived from authenticated user context; this slice extends the same rule to `AppliedResultCommand.applied_by` for `/apply` and nested `applied_result` in `/resolve`. Artifact replay/test mode keeps accepting payload identity because it is explicitly non-live replay data.

**Tech Stack:** FastAPI routes, Pydantic model copying, SQLAlchemy-backed route tests, pytest.

---

## File Structure

- Modify `backend/routes/analysis_runs.py`: override `applied_by` with `current_user.email` when the selected write service is `AnalysisReviewCommandService`.
- Modify `backend/tests/test_analysis_artifact_service.py`: add route-level regression tests for `/apply` and `/resolve` spoof attempts in DB-backed mode.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: mention applied-result identity alongside reviewer identity.

### Task 1: Write Failing Route Tests

**Files:**
- Modify: `backend/tests/test_analysis_artifact_service.py`

- [ ] **Step 1: Add `/apply` spoof regression test**

Add this test near the existing DB analysis route tests:

```python
def test_analysis_run_db_apply_route_uses_authenticated_applied_by_identity(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: fake_tier0_user("authenticated@local")
        app.dependency_overrides[get_analysis_artifact_service] = fail_if_artifact_service_is_used
        client = TestClient(app)

        client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/resolve",
            json={
                "reviewer_id": "spoofed@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
            },
        )

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/apply",
            json={
                "applied_value": "12300",
                "applied_unit": "kWh",
                "applied_policy": "ACCEPT_PROXY",
                "applied_by": "spoofed@local",
                "applied_at": "2026-06-01T10:16:00",
            },
        )

        assert response.status_code == 201
        assert response.json()["applied_by"] == "authenticated@local"
        assert session.query(AnalysisAppliedResult).one().applied_by == "authenticated@local"
```

- [ ] **Step 2: Add nested `/resolve` applied-result spoof regression test**

```python
def test_analysis_run_db_resolve_route_uses_authenticated_applied_by_identity(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        session = make_session()
        import_analysis_artifact_bundle(session, generate_analyzed_run(Path(tmpdir)))
        monkeypatch.setenv("ANALYSIS_READ_SOURCE", "db")
        monkeypatch.setenv("ANALYSIS_DB_BUNDLE_ID", "anomaly_mvp_v1_seed_1")
        monkeypatch.setattr(analysis_runs_route, "open_analysis_db_session", lambda: session)

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_current_user] = lambda: fake_tier0_user("authenticated@local")
        app.dependency_overrides[get_analysis_artifact_service] = fail_if_artifact_service_is_used
        client = TestClient(app)

        response = client.post(
            "/api/analysis-runs/AR-0002/review-queue/RQ-0005/resolve",
            json={
                "reviewer_id": "spoofed-reviewer@local",
                "action": "ACCEPT_PROXY",
                "review_status": "ACCEPTED_EXCEPTION",
                "resolution_status": "RESOLVED",
                "review_reason": "proxy_reasonable",
                "comment": "accepted baseline proxy",
                "created_at": "2026-06-01T10:15:00",
                "applied_result": {
                    "applied_value": "12300",
                    "applied_unit": "kWh",
                    "applied_policy": "ACCEPT_PROXY",
                    "applied_by": "spoofed-applier@local",
                    "applied_at": "2026-06-01T10:16:00",
                },
            },
        )

        assert response.status_code == 201
        assert response.json()["review_event"]["reviewer_id"] == "authenticated@local"
        assert response.json()["applied_result"]["applied_by"] == "authenticated@local"
        assert session.query(AnalysisAppliedResult).one().applied_by == "authenticated@local"
```

- [ ] **Step 3: Run the new tests and verify RED**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend/tests/test_analysis_artifact_service.py::test_analysis_run_db_apply_route_uses_authenticated_applied_by_identity backend/tests/test_analysis_artifact_service.py::test_analysis_run_db_resolve_route_uses_authenticated_applied_by_identity -q
```

Expected: FAIL because `applied_by` is still read from the payload.

### Task 2: Harden DB-Backed Route Identity

**Files:**
- Modify: `backend/routes/analysis_runs.py`

- [ ] **Step 1: Override direct applied result identity**

Change the DB service branch in `append_applied_result()`:

```python
if isinstance(service, AnalysisReviewCommandService):
    result = payload.model_copy(update={"applied_by": current_user.email})
    return service.append_applied_result(
        analysis_run_id=analysis_run_id,
        queue_item_id=queue_item_id,
        result=result,
    )
```

- [ ] **Step 2: Override nested applied result identity**

Change the DB service branch in `resolve_review_item()`:

```python
applied_result = (
    payload.applied_result.model_copy(update={"applied_by": current_user.email})
    if payload.applied_result is not None
    else None
)
command = payload.model_copy(
    update={
        "reviewer_id": current_user.email,
        "applied_result": applied_result,
    }
)
```

- [ ] **Step 3: Run targeted tests and verify GREEN**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend/tests/test_analysis_artifact_service.py::test_analysis_run_db_apply_route_uses_authenticated_applied_by_identity backend/tests/test_analysis_artifact_service.py::test_analysis_run_db_resolve_route_uses_authenticated_applied_by_identity -q
```

Expected: PASS.

### Task 3: Document The Identity Boundary

**Files:**
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Update reviewer identity guardrail**

Under Guardrail 1, state that DB-backed live review events and applied results derive `reviewer_id` / `applied_by` from authenticated runtime context. Payload identity remains acceptable only for explicit artifact replay/test mode.

### Task 4: Verification And PR

**Files:**
- All changed files

- [ ] **Step 1: Run targeted verification**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend/tests/test_analysis_artifact_service.py -q
```

Expected: PASS.

- [ ] **Step 2: Run backend verification**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend/tests -q
```

Expected: PASS.

- [ ] **Step 3: Inspect diff**

Run: `git diff --stat` and `git diff --check`

Expected: one route file, one test file, one architecture doc, one plan doc; no whitespace errors.

- [ ] **Step 4: Commit**

```bash
git add backend/routes/analysis_runs.py backend/tests/test_analysis_artifact_service.py docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-analysis-applied-identity.md
git commit -m "feat: harden analysis applied identity"
```

- [ ] **Step 5: Push and open draft PR**

Push branch `codex/analysis-applied-identity` and open a draft PR against `main`.
