# Decision Receipt Rollup Publish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a minimal `DecisionReceipt` v0 for successful rollup snapshot publish transitions.

**Architecture:** `DecisionReceipt` does not replace `RollupSnapshotStatusEvent`. A successful `APPROVED -> PUBLISHED` transition creates the status event and a receipt in the same database transaction; the receipt references the status event and stores canonical input/result hashes. This PR is implementation-bound evidence only, not an ActionGate or policy-bundle system.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, pytest, existing `canonical_hash` / `canonical_json` helpers.

---

## File Structure

- Create `backend/services/decision_receipt_service.py`: build rollup publish input/result payloads, hash them with `canonical_hash`, and create receipt rows.
- Modify `backend/database/models.py`: add `DecisionReceipt`.
- Create `backend/alembic/versions/20260603_0002_decision_receipts.py`: create/drop `decision_receipts`.
- Modify `backend/services/rollup_snapshot_command_service.py`: create a receipt only when `to_status == "PUBLISHED"` for the publish command.
- Modify `backend/routes/rollup_snapshots.py`: pass authenticated user company id into `mark_published`.
- Modify `backend/tests/test_rollup_snapshot_command_service.py`: service-level receipt, hash, guard-failure, and rollback coverage.
- Modify `backend/tests/test_rollup_snapshot_routes.py`: route-level authenticated actor company id coverage.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: document DecisionReceipt v0 scope and non-goals.

## Non-Goals

- Do not create DENY receipts.
- Do not add ActionGatePolicy, policy catalogs, policy bundle hashes, replay endpoints, or receipt viewer APIs.
- Do not attach receipts to every command.
- Do not delete `AuditLog` or replace `RollupSnapshotStatusEvent`.

---

### Task 1: Schema And Model

**Files:**
- Modify: `backend/database/models.py`
- Create: `backend/alembic/versions/20260603_0002_decision_receipts.py`
- Test: `backend/tests/test_rollup_snapshot_command_service.py`

- [ ] **Step 1: Add failing publish receipt test**

Add a test asserting a publish creates one `DecisionReceipt` linked to the publish `RollupSnapshotStatusEvent`.

- [ ] **Step 2: Add `DecisionReceipt` model**

Fields:

```text
decision_receipt_id: str primary key
status_event_id: str FK rollup_snapshot_status_events.event_id
action: rollup_snapshot.publish
subject_type: RollupSnapshot
subject_id: snapshot_id
actor_user_id: email
actor_company_id: int nullable
outcome: ALLOW
input_payload_schema_version: rollup_publish_input_payload.v1
input_payload_hash: sha256 hex
result_payload_schema_version: rollup_publish_result_payload.v1
result_payload_hash: sha256 hex
reproducibility_level: implementation_bound
created_at: changed_at
```

- [ ] **Step 3: Add Alembic revision**

Create `decision_receipts` with indexes on `decision_receipt_id`, `status_event_id`, `subject_id`, and `actor_company_id`.

### Task 2: Receipt Service

**Files:**
- Create: `backend/services/decision_receipt_service.py`
- Test: `backend/tests/test_rollup_snapshot_command_service.py`

- [ ] **Step 1: Build publish input payload**

The input payload contains the snapshot state before publication and the snapshot item source emission lifecycle statuses read by the publish guard.

- [ ] **Step 2: Build publish result payload**

The result payload contains the published snapshot state and `status_event_id`.

- [ ] **Step 3: Create receipt row**

Use `canonical_hash(input_payload)` and `canonical_hash(result_payload)`. Generate ids as `DR-0001`, `DR-0002`, etc.

### Task 3: Rollup Publish Wiring

**Files:**
- Modify: `backend/services/rollup_snapshot_command_service.py`
- Modify: `backend/routes/rollup_snapshots.py`
- Test: `backend/tests/test_rollup_snapshot_command_service.py`
- Test: `backend/tests/test_rollup_snapshot_routes.py`

- [ ] **Step 1: Capture publish input before mutation**

Build the input payload after the publish guard passes and before changing snapshot status to `PUBLISHED`.

- [ ] **Step 2: Insert status event and receipt in one transaction**

Create `RollupSnapshotStatusEvent`, update the snapshot, create `DecisionReceipt`, then commit once.

- [ ] **Step 3: Pass authenticated company id from route**

`publish_rollup_snapshot()` passes `current_user.company_id` to `mark_published()`.

### Task 4: Transaction And Non-Goal Guards

**Files:**
- Modify: `backend/tests/test_rollup_snapshot_command_service.py`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add guard-failure test**

If source `AcceptedEmission.lifecycle_status` is not `CREATED`, publish fails and no receipt is created.

- [ ] **Step 2: Add rollback test**

Monkeypatch receipt creation to raise, then assert snapshot remains `APPROVED`, no publish status event remains, and no receipt remains.

- [ ] **Step 3: Document v0 scope**

Document that PR11 is `implementation_bound` evidence for rollup publish only.

### Task 5: Verification And PR

**Files:**
- All files above.

- [ ] **Step 1: Run targeted tests**

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q tests\test_rollup_snapshot_command_service.py tests\test_rollup_snapshot_routes.py
```

- [ ] **Step 2: Run full backend tests**

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

- [ ] **Step 3: Run diff check**

```powershell
git diff --check
```

- [ ] **Step 4: Commit and open draft PR**

Commit message:

```text
feat: add decision receipt for rollup publish
```

PR title:

```text
[codex] add minimal decision receipt for rollup publish
```
