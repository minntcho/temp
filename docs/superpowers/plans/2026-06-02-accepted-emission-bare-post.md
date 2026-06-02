# Accepted Emission Bare POST Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let `POST /api/accepted-emissions/from-submission/{submission_id}` work without a JSON body, using the authenticated user and server timestamp fallback.

**Architecture:** Keep the promotion request model optional. The route still ignores payload `accepted_by`; if the request body is absent, it uses `utc_timestamp()` for `accepted_at`.

**Tech Stack:** FastAPI, Pydantic, pytest, SQLAlchemy SQLite route tests.

---

## File Structure

- Modify `backend/tests/test_accepted_emission_routes.py`: add a regression test for bodyless promotion POST.
- Modify `backend/routes/accepted_emissions.py`: make `AcceptedEmissionPromotionRequest` optional and guard `request.accepted_at`.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: document that explicit promotion can be a bare POST because actor/time defaults are server-side.

## Tasks

### Task 1: RED Test

**Files:**
- Modify: `backend/tests/test_accepted_emission_routes.py`

- [ ] **Step 1: Write failing test**

```python
def test_promote_submission_accepts_bare_post_with_server_timestamp(monkeypatch):
    monkeypatch.setattr(accepted_emissions, "utc_timestamp", lambda: "2026-06-02T12:34:56")
    response = client.post(f"/api/accepted-emissions/from-submission/{submission.sub_id}")
    assert response.status_code == 201
    assert response.json()["data"]["accepted_at"] == "2026-06-02T12:34:56"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONPATH='backend;.'; pytest backend/tests/test_accepted_emission_routes.py::test_promote_submission_accepts_bare_post_with_server_timestamp -q`

Expected: FAIL with `422` because the request body is currently required.

### Task 2: GREEN Implementation

**Files:**
- Modify: `backend/routes/accepted_emissions.py`

- [ ] **Step 1: Make request optional**

```python
def promote_submission_to_accepted_emission(
    submission_id: int,
    request: AcceptedEmissionPromotionRequest | None = None,
    ...
):
    accepted_at = request.accepted_at if request and request.accepted_at else utc_timestamp()
```

- [ ] **Step 2: Run targeted route test**

Run: `$env:PYTHONPATH='backend;.'; pytest backend/tests/test_accepted_emission_routes.py -q`

Expected: PASS.

### Task 3: Validation

**Files:**
- Modified files from Tasks 1-2.

- [ ] **Step 1: Run backend checks**

Run:

```powershell
$env:PYTHONPATH='backend;.'
pytest backend/tests/test_accepted_emission_routes.py backend/tests/test_accepted_emission_command_service.py -q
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
git add backend/routes/accepted_emissions.py backend/tests/test_accepted_emission_routes.py docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-accepted-emission-bare-post.md
git commit -m "fix accepted emission bare post"
```

- [ ] **Step 3: Push and open draft PR**

```powershell
git push -u origin codex/fix-accepted-emission-bare-post
```

Create a draft PR titled `fix accepted emission bare post`.
