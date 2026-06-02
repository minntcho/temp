# Accepted Emission Promotion API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Tier-0 live API path that previews eligibility and explicitly promotes an eligible reviewed submission into a rollup-eligible `AcceptedEmission`.

**Architecture:** Keep promotion as an explicit Tier-0 command instead of coupling it automatically to governance approval. The new route delegates eligibility reads to `AcceptedEmissionEligibilityService` and promotion writes to `AcceptedEmissionCommandService`, so route code handles only auth, request shaping, timestamps, and HTTP errors.

**Tech Stack:** FastAPI, SQLAlchemy, Pydantic, pytest, FastAPI `TestClient`.

---

## Scope

This plan implements only the accepted-emission promotion API slice.

Included:
- `GET /api/accepted-emissions/submissions/{submission_id}/eligibility`
- `POST /api/accepted-emissions/from-submission/{submission_id}`
- Tier-0 auth through existing `TierChecker`
- route tests for success, duplicate promotion, missing submission, non-eligible promotion conflict, and supplier-tier rejection on both preview and promote routes
- architecture doc route-surface update

Excluded:
- Alembic baseline
- publish-readiness service
- unresolved snapshot issue checks
- frontend buttons or dashboard flow
- automatic promotion during governance approval

---

## File Structure

- Create: `backend/routes/accepted_emissions.py`
  - Defines the accepted-emission API router.
  - Converts service errors into HTTP status codes.
  - Uses `current_user.email` as `accepted_by`; request payload cannot spoof actor identity.

- Modify: `backend/main.py`
  - Imports and includes the new router.

- Create: `backend/tests/test_accepted_emission_routes.py`
  - Covers route behavior through `TestClient`.
  - Uses in-memory SQLite and existing runtime review helpers.
  - Keeps `accepted_at` as a string for this slice because current analysis/review timestamps are string-backed; route tests document actor spoof protection instead of widening timestamp validation.

- Modify: `docs/architecture/README.md`
  - Adds the accepted-emission route to the current implementation surface.

- Modify: `docs/architecture/runtime-authority-transition-plan.md`
  - Records that the command service now has an explicit Tier-0 route surface.

---

### Task 1: Add Failing Route Tests

**Files:**
- Create: `backend/tests/test_accepted_emission_routes.py`

- [ ] **Step 1: Write the failing route tests**

Create `backend/tests/test_accepted_emission_routes.py` with this content:

```python
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base, get_db
from database.models import AcceptedEmission, ActivityData, Submission
from main import app
from routes.auth import get_current_user
from services.analysis_runtime_service import AnalysisRuntimeService
from services.governance_service import GovernanceService
from services.review_queue_service import ReviewQueueService


def test_get_accepted_emission_eligibility_for_reviewed_submission():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/accepted-emissions/submissions/{submission.sub_id}/eligibility")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["submission_id"] == submission.sub_id
    assert payload["data"]["eligible"] is True
    assert payload["data"]["reason"] == "eligible_for_accepted_emission"
    assert payload["data"]["target_authority"] == "AcceptedEmission"
    assert session.query(AcceptedEmission).count() == 0


def test_promote_submission_to_accepted_emission_uses_authenticated_user():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={
                "accepted_at": "2026-06-02T12:00:00",
                "accepted_by": "payload-spoof@local",
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["accepted_emission_id"] == "AE-0001"
    assert payload["data"]["sub_id"] == submission.sub_id
    assert payload["data"]["accepted_by"] == "buyer-admin@local"
    assert payload["data"]["accepted_at"] == "2026-06-02T12:00:00"

    row = session.query(AcceptedEmission).one()
    assert row.accepted_by == "buyer-admin@local"
    assert row.accepted_at == "2026-06-02T12:00:00"


def test_promote_submission_returns_conflict_for_duplicate_promotion():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        first_response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={"accepted_at": "2026-06-02T12:00:00"},
        )
        second_response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={"accepted_at": "2026-06-02T12:05:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert "already has accepted emission" in second_response.json()["detail"]
    assert session.query(AcceptedEmission).count() == 1


def test_promote_submission_returns_conflict_when_not_eligible():
    session = make_session()
    submission = Submission(
        company_id=101,
        product_id=501,
        reporting_month="2026-06",
        workflow_status="ACCEPTED",
        total_tco2eq=42.0,
    )
    session.add(submission)
    session.commit()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={"accepted_at": "2026-06-02T12:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 409
    assert "missing_analysis_review_trace" in response.json()["detail"]
    assert session.query(AcceptedEmission).count() == 0


def test_get_accepted_emission_eligibility_returns_not_found_for_missing_submission():
    session = make_session()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    try:
        response = client.get("/api/accepted-emissions/submissions/404/eligibility")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
    assert "submission not found" in response.json()["detail"]


def test_get_accepted_emission_eligibility_rejects_supplier_tier_user():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.get(f"/api/accepted-emissions/submissions/{submission.sub_id}/eligibility")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403


def test_promote_submission_rejects_supplier_tier_user():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_supplier_user
    client = TestClient(app)

    try:
        response = client.post(
            f"/api/accepted-emissions/from-submission/{submission.sub_id}",
            json={"accepted_at": "2026-06-02T12:00:00"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    assert session.query(AcceptedEmission).count() == 0


def create_pcf_runtime_submission(session):
    payload = {
        "reporting_month": "2026-06",
        "rawInputMaterial": "mystery laminate",
        "totalFactoryPower": 12000,
        "targetLineOutput": 275,
    }
    submission = Submission(
        company_id=101,
        product_id=501,
        reporting_month="2026-06",
        workflow_status="SUBMITTED",
        total_tco2eq=42.0,
    )
    session.add(submission)
    session.flush()

    activity = ActivityData(
        sub_id=submission.sub_id,
        raw_input=payload["rawInputMaterial"],
        normalized_material="UNKNOWN",
        raw_input_data=payload["targetLineOutput"],
        total_power=payload["totalFactoryPower"],
    )
    session.add(activity)
    session.flush()

    review_items = ReviewQueueService.build_mock_review_items(payload)
    AnalysisRuntimeService.create_for_pcf_submission(
        session,
        submission=submission,
        activity=activity,
        payload=payload,
        review_items=review_items,
    )
    ReviewQueueService.create_review_logs(
        session,
        submission.sub_id,
        review_items=review_items,
    )
    session.commit()
    session.refresh(submission)
    return submission


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def fake_buyer_user():
    return SimpleNamespace(
        email="buyer-admin@local",
        company_id=1,
        company=SimpleNamespace(tier_level=0),
    )


def fake_supplier_user():
    return SimpleNamespace(
        email="supplier@local",
        company_id=2,
        company=SimpleNamespace(tier_level=1),
    )
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend\tests\test_accepted_emission_routes.py -q
```

Expected: tests fail with `404` responses for `/api/accepted-emissions/...` because the route does not exist yet.

- [ ] **Step 3: Commit the failing tests**

```powershell
git add backend\tests\test_accepted_emission_routes.py
git commit -m "test: cover accepted emission promotion routes"
```

---

### Task 2: Implement Accepted Emission Route

**Files:**
- Create: `backend/routes/accepted_emissions.py`

- [ ] **Step 1: Create the route module**

Create `backend/routes/accepted_emissions.py` with this content:

```python
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User
from routes.auth import TierChecker
from services.accepted_emission_command_service import (
    AcceptedEmissionCommandService,
    AcceptedEmissionPromotionError,
)
from services.accepted_emission_eligibility_service import AcceptedEmissionEligibilityService

router = APIRouter(prefix="/api/accepted-emissions", tags=["Accepted Emissions"])


class AcceptedEmissionPromotionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    accepted_at: str | None = None


@router.get("/submissions/{submission_id}/eligibility")
def get_accepted_emission_eligibility(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        result = AcceptedEmissionEligibilityService.evaluate_submission(db, submission_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {"status": "success", "data": result}


@router.post("/from-submission/{submission_id}", status_code=status.HTTP_201_CREATED)
def promote_submission_to_accepted_emission(
    submission_id: int,
    request: AcceptedEmissionPromotionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        result = AcceptedEmissionCommandService.create_for_submission(
            db,
            submission_id,
            accepted_by=current_user.email,
            accepted_at=request.accepted_at or utc_timestamp(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AcceptedEmissionPromotionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"status": "success", "data": result}


def utc_timestamp() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat()
```

- [ ] **Step 2: Run the new route tests and verify they still fail only because the router is not mounted**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend\tests\test_accepted_emission_routes.py -q
```

Expected: tests still fail with `404` responses because `backend/main.py` has not included `accepted_emissions.router`.

- [ ] **Step 3: Commit route module**

```powershell
git add backend\routes\accepted_emissions.py
git commit -m "feat: add accepted emission promotion route"
```

---

### Task 3: Mount Router In Backend App

**Files:**
- Modify: `backend/main.py`

- [ ] **Step 1: Update imports and router registration**

Modify `backend/main.py` so the route import includes `accepted_emissions`:

```python
from routes import accepted_emissions, analysis_runs, anomalies, auth, governance, pcf, rollup_snapshots, x_resolution
```

Add the router include after `governance.router` and before artifact/analysis surfaces:

```python
app.include_router(auth.router)
app.include_router(pcf.router)
app.include_router(governance.router)
app.include_router(accepted_emissions.router)
app.include_router(anomalies.router)
app.include_router(analysis_runs.router)
app.include_router(x_resolution.router)
app.include_router(rollup_snapshots.router)
```

- [ ] **Step 2: Run route tests and verify they pass**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend\tests\test_accepted_emission_routes.py -q
```

Expected: `7 passed`.

- [ ] **Step 3: Run related service and rollup tests**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend\tests\test_accepted_emission_command_service.py backend\tests\test_accepted_emission_eligibility.py backend\tests\test_rollup_authority_label.py -q
```

Expected: all selected tests pass.

- [ ] **Step 4: Commit router mounting**

```powershell
git add backend\main.py
git commit -m "feat: mount accepted emission routes"
```

---

### Task 4: Document API Surface

**Files:**
- Modify: `docs/architecture/README.md`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add accepted-emission route to current implementation surface**

In `docs/architecture/README.md`, under `## Current Implementation Surface`, add this bullet after the `backend/routes/analysis_runs.py` bullet:

```markdown
- `backend/routes/accepted_emissions.py`: Tier-0 eligibility preview and explicit promotion from reviewed submissions into rollup-eligible `AcceptedEmission` rows.
```

- [ ] **Step 2: Add route direction to recommended PR order context**

In `docs/architecture/README.md`, under the `5. Accepted emission` recommended PR item, add this sentence:

```markdown
   Expose promotion as an explicit Tier-0 action so governance approval and rollup eligibility remain auditable separately.
```

- [ ] **Step 3: Add route surface to runtime authority transition plan**

In `docs/architecture/runtime-authority-transition-plan.md`, in the surface table, replace this row:

```markdown
| `AcceptedEmission` / `backend/services/accepted_emission_command_service.py` | Creates accepted-emission records from eligible reviewed submissions | First rollup-eligible emission authority | Creation is guarded by eligibility checks; rollup consumes `AcceptedEmission` rows. |
```

with this row:

```markdown
| `AcceptedEmission` / `backend/services/accepted_emission_command_service.py` / `backend/routes/accepted_emissions.py` | Creates accepted-emission records from eligible reviewed submissions and exposes Tier-0 eligibility preview plus explicit promotion | First rollup-eligible emission authority | Creation is guarded by eligibility checks; rollup consumes `AcceptedEmission` rows. Promotion remains an explicit Tier-0 command, not an automatic governance side effect. |
```

- [ ] **Step 4: Commit docs update**

```powershell
git add docs\architecture\README.md docs\architecture\runtime-authority-transition-plan.md
git commit -m "docs: record accepted emission promotion API"
```

---

### Task 5: Final Verification

**Files:**
- Verify: `backend/routes/accepted_emissions.py`
- Verify: `backend/main.py`
- Verify: `backend/tests/test_accepted_emission_routes.py`
- Verify: `docs/architecture/README.md`
- Verify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Run targeted backend tests**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend\tests\test_accepted_emission_routes.py backend\tests\test_accepted_emission_command_service.py backend\tests\test_accepted_emission_eligibility.py backend\tests\test_rollup_authority_label.py -q
```

Expected: all selected tests pass.

- [ ] **Step 2: Run backend test suite**

Run:

```powershell
$env:PYTHONPATH='backend;.'; python -m pytest backend\tests -q
```

Expected: backend tests pass. Warnings about Pydantic/FastAPI deprecations may appear; they are existing warnings and not part of this slice.

- [ ] **Step 3: Check git status**

Run:

```powershell
git status -sb
```

Expected: clean working tree after commits, or only intentional uncommitted changes if execution is being reviewed before commit.

---

## Self-Review

- Spec coverage: The plan adds eligibility preview, explicit promotion, Tier-0 enforcement, authenticated actor authority, duplicate protection through the existing service, missing-submission handling, and documentation.
- Placeholder scan: No task uses deferred placeholders. Each code-changing step includes concrete code or exact text to add.
- Type consistency: Route names, request model names, response envelope shape, and service method signatures match the current codebase.
- Scope discipline: Alembic, publish readiness, unresolved snapshot checks, route separation, and frontend lifecycle are intentionally outside this first PR.

---

## Execution Handoff

Plan complete. Two execution options:

1. **Subagent-Driven (recommended)** - Dispatch a fresh subagent per task, review between tasks, fast iteration.
2. **Inline Execution** - Execute tasks in this session using `superpowers:executing-plans`, with checkpoints for review.
