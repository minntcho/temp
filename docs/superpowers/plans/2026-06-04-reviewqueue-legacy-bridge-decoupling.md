# ReviewQueue Legacy Bridge Decoupling Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Decouple the Review Queue UI from the `ValidationLog` bridge by discovering the frontend view contract, adding a transitional bridge-free backend read API, switching the frontend to runtime references, and defining legacy retirement triggers.

**Architecture:** Keep authority writes unchanged. Add a frontend-facing `ReviewQueueViewItem` contract first, then add a backend `ReviewQueueReadViewService` that adapts internal `ReviewQueueProjectionService` output into a bridge-free external v2 response. Treat `/api/governance/review-queue-v2` as a transitional endpoint; the canonical endpoint returns to `/api/governance/review-queue` after the legacy flat response is retired.

**Tech Stack:** Next.js 14, TypeScript, TanStack Query, FastAPI, SQLAlchemy, pytest, Node-based frontend model tests.

---

## Scope

This plan implements only the Review Queue bridge decoupling slice. It does not introduce a general Read View platform, materialized projection tables, global dashboard contracts, `DecisionEvent`, or `DecisionReceipt` changes.

## Current Touchpoints

- `frontend/src/components/dashboard/ReviewQueuePanel.tsx` directly calls `GET /api/governance/review-queue` and casts to `ReviewQueueItem[]`.
- `frontend/src/components/dashboard/ReviewQueueSummaryPanel.tsx` directly calls the same legacy endpoint.
- `frontend/src/components/dashboard/TransformationDashboard.tsx` directly calls the same legacy endpoint.
- `frontend/src/components/dashboard/reviewQueueModel.ts` exposes bridge fields (`review_item_id`, `queue_status`, `bridge_status`, `bridge_status_source`, `runtime_status_source`) in the component-facing `ReviewQueueItem` type.
- `backend/routes/governance.py` exposes legacy flat review queue and legacy comparison by `review_item_id`.
- `backend/routes/analysis_runs.py` already exposes direct runtime comparison: `GET /api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}/comparison`.
- `backend/services/review_queue_projection_service.py` already creates an internal sectioned projection with `legacy_bridge`; v2 must adapt from this shape and not expose `legacy_bridge` as a primary frontend contract.

## File Structure

- Create `frontend/src/components/dashboard/reviewQueueApi.ts`
  - Owns legacy API fetching, v2 API fetching, and conversion into `ReviewQueueViewItem`.
  - Keeps backend response shapes out of React components.
- Modify `frontend/src/components/dashboard/reviewQueueModel.ts`
  - Add component-facing `ReviewQueueViewItem`.
  - Keep `ReviewQueueItem` as legacy/demo/raw input type.
  - Move helpers to accept `ReviewQueueViewItem` where the UI consumes items.
- Modify `frontend/src/components/dashboard/ReviewQueuePanel.tsx`
  - Fetch through `fetchReviewQueueViewItems()`.
  - Use `ReviewQueueViewItem`.
- Modify `frontend/src/components/dashboard/ReviewQueueSummaryPanel.tsx`
  - Fetch through `fetchReviewQueueViewItems()`.
  - Use `ReviewQueueViewItem`.
- Modify `frontend/src/components/dashboard/TransformationDashboard.tsx`
  - Fetch through `fetchReviewQueueViewItems()`.
  - Use `ReviewQueueViewItem`.
- Modify `frontend/scripts/review-queue-model.test.cjs`
  - Assert that the component-facing view item excludes bridge fields and discovers the actual UI contract.
- Modify `backend/services/review_runtime_context_service.py`
  - Add a context-boundary method for listing review runtime links across the queue.
- Create `backend/services/review_queue_read_view_service.py`
  - Converts internal projections into external v2 read items.
- Modify `backend/routes/governance.py`
  - Add transitional `GET /api/governance/review-queue-v2`.
  - Later add deprecation headers to legacy routes.
- Modify `backend/tests/test_governance_analysis_events.py`
  - Add route tests for v2 response and legacy comparison retirement path.
- Modify `backend/tests/test_review_queue_projection_service.py`
  - Keep internal projection coverage intact; do not change it to match v2 external response.
- Modify `docs/architecture/review-queue-projection-contract.md`
  - Add the external v2 read contract and clarify that internal `legacy_bridge` is not a frontend dependency.
- Modify `docs/architecture/validation-log-bridge-retirement.md`
  - Add retirement triggers for legacy Review Queue surface.

---

### Task 0: Baseline Verification

**Files:**
- Read: `frontend/src/components/dashboard/ReviewQueuePanel.tsx`
- Read: `frontend/src/components/dashboard/ReviewQueueSummaryPanel.tsx`
- Read: `frontend/src/components/dashboard/TransformationDashboard.tsx`
- Read: `frontend/src/components/dashboard/reviewQueueModel.ts`
- Read: `backend/routes/governance.py`
- Read: `backend/routes/analysis_runs.py`
- Read: `backend/services/review_queue_projection_service.py`

- [ ] **Step 1: Confirm the worktree is clean**

Run:

```powershell
git status --short
```

Expected: no output, or only files intentionally created for this plan if the plan has already been committed.

- [ ] **Step 2: Run frontend Review Queue model test before changes**

Run:

```powershell
cd frontend
npm run test:review-queue
```

Expected: `review queue model tests passed`.

- [ ] **Step 3: Run backend Review Queue/governance tests before changes**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests\test_governance_analysis_events.py backend\tests\test_review_queue_projection_service.py -q
```

Expected: both targeted backend test files pass.

- [ ] **Step 4: Commit nothing**

No code changed in this task. Do not commit.

---

### Task 1: PR0 Frontend Contract Discovery

**Files:**
- Create: `frontend/src/components/dashboard/reviewQueueApi.ts`
- Modify: `frontend/src/components/dashboard/reviewQueueModel.ts`
- Modify: `frontend/scripts/review-queue-model.test.cjs`

- [ ] **Step 1: Write the failing frontend contract test**

Append these assertions to `frontend/scripts/review-queue-model.test.cjs` after the `resolvedApi` assertions:

```js
const {
  toReviewQueueViewItem,
} = moduleRef.exports;

const legacyViewItem = toReviewQueueViewItem({
  ...apiOnlyItems[0],
  review_item_id: 777,
  queue_status: 'OPEN',
  bridge_status: 'CLOSED',
  bridge_status_source: 'validation_log',
  runtime_status_source: 'analysis_review_event_projection',
  synthetic_bundle_id: 'pcf_runtime',
  analysis_run_id: 'AR-0001',
  queue_item_id: 'RQ-0001',
});

assert.equal(legacyViewItem.item_key, 'legacy:777');
assert.equal(legacyViewItem.sub_id, 9001);
assert.equal(legacyViewItem.runtime_ref.analysis_run_id, 'AR-0001');
assert.equal(legacyViewItem.runtime_ref.queue_item_id, 'RQ-0001');
assert.equal(legacyViewItem.status.review_status, undefined);
assert.equal(legacyViewItem.status.resolution_status, undefined);
assert.equal(Object.hasOwn(legacyViewItem, 'review_item_id'), false);
assert.equal(Object.hasOwn(legacyViewItem, 'queue_status'), false);
assert.equal(Object.hasOwn(legacyViewItem, 'bridge_status'), false);
assert.equal(Object.hasOwn(legacyViewItem, 'bridge_status_source'), false);
```

- [ ] **Step 2: Run the test to verify it fails**

Run:

```powershell
cd frontend
npm run test:review-queue
```

Expected: fail because `toReviewQueueViewItem` is not exported.

- [ ] **Step 3: Add the component-facing view item contract**

In `frontend/src/components/dashboard/reviewQueueModel.ts`, add these interfaces after `ReviewQueueItem`:

```ts
export interface ReviewQueueRuntimeRef {
  synthetic_bundle_id?: string;
  analysis_run_id?: string;
  queue_item_id?: string;
  initial_result_id?: string;
}

export interface ReviewQueueViewStatus {
  review_status?: string;
  resolution_status?: string;
}

export interface ReviewQueueViewItem {
  item_key: string;
  sub_id?: number;
  field_path: string;
  field_label?: string;
  raw_value: string | number;
  normalized_value?: string | number;
  engine: string;
  decision: string;
  candidate_json: ReviewCandidate[];
  confidence?: number;
  ai_status?: string;
  admin_action?: string;
  status: ReviewQueueViewStatus;
  runtime_ref: ReviewQueueRuntimeRef;
  rfi_template_draft?: string | null;
  created_at?: string | null;
  source_queue_item_id?: string;
  source_analysis_run_id?: string;
  source_batch_id?: string;
  source_item_type?: string;
  compat?: {
    legacy_review_item_id?: number;
  };
}
```

Add this mapper near `resolveReviewQueueItems`:

```ts
export function toReviewQueueViewItem(item: ReviewQueueItem): ReviewQueueViewItem {
  const legacyId =
    item.review_item_id !== undefined && item.review_item_id !== null
      ? Number(item.review_item_id)
      : undefined;
  const itemKey = item.source_queue_item_id || (legacyId ? `legacy:${legacyId}` : getReviewItemRuntimeKey(item) || getReviewItemKey(item));

  return {
    item_key: itemKey,
    sub_id: item.sub_id,
    field_path: item.field_path,
    field_label: item.field_label,
    raw_value: item.raw_value,
    normalized_value: item.normalized_value,
    engine: item.engine,
    decision: item.decision,
    candidate_json: item.candidate_json || [],
    confidence: item.confidence,
    ai_status: item.ai_status,
    admin_action: item.admin_action,
    status: {
      review_status: item.review_status,
      resolution_status: item.resolution_status,
    },
    runtime_ref: {
      synthetic_bundle_id: item.synthetic_bundle_id || item.source_batch_id,
      analysis_run_id: item.analysis_run_id || item.source_analysis_run_id,
      queue_item_id: item.queue_item_id || item.source_queue_item_id,
    },
    rfi_template_draft: item.rfi_template_draft,
    created_at: item.created_at,
    source_queue_item_id: item.source_queue_item_id,
    source_analysis_run_id: item.source_analysis_run_id,
    source_batch_id: item.source_batch_id,
    source_item_type: item.source_item_type,
    compat: legacyId ? { legacy_review_item_id: legacyId } : undefined,
  };
}
```

- [ ] **Step 4: Run the test to verify it passes**

Run:

```powershell
cd frontend
npm run test:review-queue
```

Expected: `review queue model tests passed`.

- [ ] **Step 5: Create the API adapter shell**

Create `frontend/src/components/dashboard/reviewQueueApi.ts`:

```ts
import apiClient from '@/lib/api';
import {
  ReviewQueueItem,
  ReviewQueueViewItem,
  toReviewQueueViewItem,
} from './reviewQueueModel';

interface LegacyReviewQueueResponse {
  items: ReviewQueueItem[];
}

export async function fetchLegacyReviewQueueViewItems(): Promise<ReviewQueueViewItem[]> {
  const response = await apiClient.get<LegacyReviewQueueResponse>('/api/governance/review-queue');
  return response.data.items.map(toReviewQueueViewItem);
}

export async function fetchReviewQueueViewItems(): Promise<ReviewQueueViewItem[]> {
  return fetchLegacyReviewQueueViewItems();
}
```

- [ ] **Step 6: Commit PR0 contract discovery**

Run:

```powershell
git add frontend/src/components/dashboard/reviewQueueApi.ts frontend/src/components/dashboard/reviewQueueModel.ts frontend/scripts/review-queue-model.test.cjs
git commit -m "refactor: discover review queue view item contract"
```

---

### Task 2: PR0 Move React Components Behind the Adapter

**Files:**
- Modify: `frontend/src/components/dashboard/ReviewQueuePanel.tsx`
- Modify: `frontend/src/components/dashboard/ReviewQueueSummaryPanel.tsx`
- Modify: `frontend/src/components/dashboard/TransformationDashboard.tsx`
- Modify: `frontend/src/components/dashboard/reviewQueueModel.ts`
- Modify: `frontend/scripts/review-queue-model.test.cjs`

- [ ] **Step 1: Change helper signatures to use `ReviewQueueViewItem`**

In `frontend/src/components/dashboard/reviewQueueModel.ts`, update helper signatures:

```ts
export interface AgentDraft {
  item_key: string;
  review_item_id?: number;
  raw_value: string | number;
  suggested_action: string;
  explanation: string;
  rfi_question?: string;
  target_entity_id?: string;
  status: 'draft';
  source: 'mock_agent';
  created_at: string;
}

export interface ReviewQueueResolution {
  items: ReviewQueueViewItem[];
  source: 'api' | 'demo' | 'empty';
}

export function resolveReviewQueueItems({
  apiItems,
  isError,
  showInspectionData,
}: {
  apiItems?: ReviewQueueViewItem[];
  isError: boolean;
  showInspectionData: boolean;
}): ReviewQueueResolution {
  if (apiItems && apiItems.length > 0) {
    return { items: apiItems, source: 'api' };
  }

  if (isError || showInspectionData) {
    return { items: DEMO_REVIEW_ITEMS.map(toReviewQueueViewItem), source: 'demo' };
  }

  return { items: [], source: 'empty' };
}
```

Change these function parameters from `ReviewQueueItem` to `ReviewQueueViewItem`:

```ts
export function getReviewItemKey(item: ReviewQueueViewItem) {
  return item.item_key;
}

export function getReviewItemRuntimeKey(item: ReviewQueueViewItem) {
  const bundleId = item.runtime_ref.synthetic_bundle_id || item.source_batch_id || '';
  const analysisRunId = item.runtime_ref.analysis_run_id || item.source_analysis_run_id;
  const queueItemId = item.runtime_ref.queue_item_id || item.source_queue_item_id;

  if (!analysisRunId || !queueItemId) {
    return undefined;
  }

  return `${bundleId}:${analysisRunId}:${queueItemId}`;
}

export function findXResolutionTaskForReviewItem(
  item: ReviewQueueViewItem,
  tasks: XResolutionTask[] = [],
) {
  const itemRuntimeKey = getReviewItemRuntimeKey(item);
  if (itemRuntimeKey) {
    return tasks.find((task) => getXResolutionTaskRuntimeKey(task) === itemRuntimeKey);
  }

  const rawValue = normalizeRawForMatching(item.raw_value);
  if (!rawValue) {
    return undefined;
  }

  return tasks.find((task) => normalizeRawForMatching(task.raw_value) === rawValue);
}
```

Update `buildMockAgentDraft` to read legacy id only from compatibility metadata:

```ts
export function buildMockAgentDraft(item: ReviewQueueViewItem): AgentDraft {
  const firstCandidate = item.candidate_json?.[0];
  const itemKey = getReviewItemKey(item);
  const base = {
    item_key: itemKey,
    review_item_id: item.compat?.legacy_review_item_id,
    raw_value: item.raw_value,
    status: 'draft' as const,
    source: 'mock_agent' as const,
    created_at: new Date().toISOString(),
  };

  // keep the existing decision branches unchanged below this base block
}
```

- [ ] **Step 2: Update frontend test inputs**

In `frontend/scripts/review-queue-model.test.cjs`, update calls to helper functions to pass view items:

```js
const materialViewItem = toReviewQueueViewItem(materialItem);
const materialDraft = buildMockAgentDraft(materialViewItem);
const outlierDraft = buildMockAgentDraft(toReviewQueueViewItem(DEMO_REVIEW_ITEMS[1]));
const evidenceDraft = buildMockAgentDraft(toReviewQueueViewItem(DEMO_REVIEW_ITEMS[2]));

const demoViewItems = DEMO_REVIEW_ITEMS.map(toReviewQueueViewItem);
const rows = buildTransformationRows(demoViewItems, {
  [getReviewItemKey(materialViewItem)]: materialDraft,
});
```

Update the `apiOnlyItems` resolution test:

```js
const resolvedApi = resolveReviewQueueItems({
  apiItems: apiOnlyItems.map(toReviewQueueViewItem),
  isError: false,
  showInspectionData: true,
});
```

- [ ] **Step 3: Run the test to verify model changes**

Run:

```powershell
cd frontend
npm run test:review-queue
```

Expected: `review queue model tests passed`.

- [ ] **Step 4: Update `ReviewQueuePanel.tsx` imports and query**

Replace `apiClient` import with:

```ts
import { fetchReviewQueueViewItems } from './reviewQueueApi';
```

Replace `ReviewQueueItem` imports with `ReviewQueueViewItem`.

Update prop types:

```ts
extraItems?: ReviewQueueViewItem[];
onAgentDraftCreated?: (item: ReviewQueueViewItem, draft: AgentDraft) => void;
```

Update the query:

```ts
const { data, isLoading, isError } = useQuery({
  queryKey: ['reviewQueue'],
  queryFn: fetchReviewQueueViewItems,
  retry: false,
});
```

Update `openManualReview` and `defaultInjectedAction` parameters to `ReviewQueueViewItem`.

- [ ] **Step 5: Update `ReviewQueueSummaryPanel.tsx` imports and query**

Replace `apiClient` import with:

```ts
import { fetchReviewQueueViewItems } from './reviewQueueApi';
```

Replace `ReviewQueueItem` with `ReviewQueueViewItem`.

Update the query:

```ts
const { data, isError } = useQuery({
  queryKey: ['reviewQueue'],
  queryFn: fetchReviewQueueViewItems,
  retry: false,
});
```

- [ ] **Step 6: Update `TransformationDashboard.tsx` imports and query**

Replace `apiClient` import with:

```ts
import { fetchReviewQueueViewItems } from './reviewQueueApi';
```

Replace `ReviewQueueItem` with `ReviewQueueViewItem`.

Update the query:

```ts
const { data, isLoading, isError } = useQuery({
  queryKey: ['reviewQueue'],
  queryFn: fetchReviewQueueViewItems,
  retry: false,
});
```

- [ ] **Step 7: Run frontend verification**

Run:

```powershell
cd frontend
npm run test:review-queue
npx tsc --noEmit
```

Expected: test passes and TypeScript exits with code 0.

- [ ] **Step 8: Commit PR0 component migration**

Run:

```powershell
git add frontend/src/components/dashboard/ReviewQueuePanel.tsx frontend/src/components/dashboard/ReviewQueueSummaryPanel.tsx frontend/src/components/dashboard/TransformationDashboard.tsx frontend/src/components/dashboard/reviewQueueModel.ts frontend/src/components/dashboard/reviewQueueApi.ts frontend/scripts/review-queue-model.test.cjs
git commit -m "refactor: route review queue components through view adapter"
```

---

### Task 3: PR1 Backend v2 Read View Service

**Files:**
- Modify: `backend/services/review_runtime_context_service.py`
- Create: `backend/services/review_queue_read_view_service.py`
- Modify: `backend/tests/test_governance_analysis_events.py`

- [ ] **Step 1: Write failing backend tests for v2 bridge stripping**

Add this test to `backend/tests/test_governance_analysis_events.py` after `test_governance_review_queue_labels_validation_log_status_as_bridge_state`:

```python
def test_governance_review_queue_v2_strips_bridge_fields_and_uses_runtime_status():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    material_link = runtime_links_for_submission(session, submission)[0]
    validation_log = session.query(ValidationLog).filter_by(queue_item_id=material_link.queue_item_id).one()
    validation_log.status = "RFI_PENDING"
    session.commit()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get("/api/governance/review-queue-v2")

    assert response.status_code == 200
    payload = response.json()
    assert payload["meta"]["schema_version"] == "review_queue_read.v2"
    item = next(row for row in payload["items"] if row["runtime_ref"]["queue_item_id"] == material_link.queue_item_id)
    assert item["status"] == {
        "review_status": "HUMAN_CONFIRMED",
        "resolution_status": "RESOLVED",
        "source": "analysis_review_event_projection",
    }
    assert item["runtime_ref"]["analysis_run_id"] == material_link.analysis_run_id
    assert item["runtime_ref"]["queue_item_id"] == material_link.queue_item_id
    assert "review_item_id" not in item
    assert "queue_status" not in item
    assert "bridge_status" not in item
    assert "bridge_status_source" not in item
    assert "legacy_bridge" not in item
```

Add this authority-write guard test:

```python
def test_governance_review_queue_v2_does_not_create_authority_records():
    session = make_session()
    create_pcf_runtime_submission(session)
    before = {
        "review_events": session.query(AnalysisReviewEvent).count(),
        "applied_results": session.query(AnalysisAppliedResult).count(),
        "audit_trails": session.query(AuditTrail).count(),
    }
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get("/api/governance/review-queue-v2")

    assert response.status_code == 200
    assert {
        "review_events": session.query(AnalysisReviewEvent).count(),
        "applied_results": session.query(AnalysisAppliedResult).count(),
        "audit_trails": session.query(AuditTrail).count(),
    } == before
```

- [ ] **Step 2: Run the tests to verify they fail**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests\test_governance_analysis_events.py::test_governance_review_queue_v2_strips_bridge_fields_and_uses_runtime_status backend\tests\test_governance_analysis_events.py::test_governance_review_queue_v2_does_not_create_authority_records -q
```

Expected: fail with 404 for `/api/governance/review-queue-v2`.

- [ ] **Step 3: Add all-queue runtime link listing behind the context boundary**

In `backend/services/review_runtime_context_service.py`, add this method to `ReviewRuntimeContextService`:

```python
    @staticmethod
    def list_all_runtime_links(db: Session) -> list[ReviewRuntimeLink]:
        direct_rows = (
            db.query(SubmissionAnalysisQueueLink)
            .order_by(
                SubmissionAnalysisQueueLink.sub_id,
                SubmissionAnalysisQueueLink.link_id,
            )
            .all()
        )
        links: list[ReviewRuntimeLink] = []
        seen: set[tuple[str, str, str]] = set()
        for row in direct_rows:
            legacy_ids = _legacy_validation_log_ids_by_queue_key(db, row.sub_id)
            link = link_from_submission_analysis_queue_link(
                row,
                legacy_validation_log_id=legacy_ids.get(
                    (row.synthetic_bundle_id, row.analysis_run_id, row.queue_item_id)
                ),
            )
            key = (link.synthetic_bundle_id, link.analysis_run_id, link.queue_item_id)
            seen.add(key)
            links.append(link)

        legacy_logs = (
            db.query(ValidationLog)
            .filter(
                ValidationLog.synthetic_bundle_id.isnot(None),
                ValidationLog.analysis_run_id.isnot(None),
                ValidationLog.queue_item_id.isnot(None),
            )
            .order_by(ValidationLog.log_id)
            .all()
        )
        for log in legacy_logs:
            link = link_from_validation_log(log)
            if link is None:
                continue
            key = (link.synthetic_bundle_id, link.analysis_run_id, link.queue_item_id)
            if key in seen:
                continue
            seen.add(key)
            links.append(link)

        return links
```

- [ ] **Step 4: Create the v2 read view service**

Create `backend/services/review_queue_read_view_service.py`:

```python
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from services.review_queue_projection_service import ReviewQueueProjectionService
from services.review_runtime_context_service import ReviewRuntimeContextService


REVIEW_QUEUE_READ_VIEW_SCHEMA_VERSION = "review_queue_read.v2"


class ReviewQueueReadViewService:
    @classmethod
    def list_items(cls, db: Session) -> dict[str, Any]:
        items = []
        for link in ReviewRuntimeContextService.list_all_runtime_links(db):
            projection = ReviewQueueProjectionService.from_runtime_link(db, link)
            items.append(cls.from_projection(projection))
        return {
            "items": items,
            "meta": {
                "schema_version": REVIEW_QUEUE_READ_VIEW_SCHEMA_VERSION,
                "endpoint_lifecycle": "transitional",
                "canonical_target": "/api/governance/review-queue",
            },
        }

    @staticmethod
    def from_projection(projection: dict[str, Any]) -> dict[str, Any]:
        observation = projection["observation"]
        runtime_status = projection.get("runtime_status") or {}
        target = projection["target"]
        runtime_ref = projection["runtime_ref"]
        return {
            "id": projection["identity"]["review_item_id"],
            "runtime_ref": runtime_ref,
            "target": target,
            "observation": {
                "field_path": observation["field_path"],
                "field_label": target.get("field_label"),
                "raw_value": observation["raw_value"],
                "normalized_value": observation.get("normalized_value"),
                "engine": observation.get("engine", "analysis_runtime"),
                "decision": observation["decision"],
                "candidate_json": observation.get("candidate_json") or [],
                "confidence": observation.get("confidence"),
                "ai_status": observation.get("ai_status", "not_run"),
                "rfi_template_draft": observation.get("rfi_template_draft"),
            },
            "status": {
                "review_status": runtime_status.get("review_status"),
                "resolution_status": runtime_status.get("resolution_status"),
                "source": runtime_status.get("source", "analysis_review_event_projection"),
            },
            "actions": {
                "can_open_comparison": bool(runtime_ref.get("analysis_run_id") and runtime_ref.get("queue_item_id")),
                "can_request_evidence": observation["decision"] in {"evidence_required", "new_catalog_candidate"},
                "can_apply_result": runtime_status.get("resolution_status") not in {"RESOLVED"},
            },
            "meta": {
                "schema_version": REVIEW_QUEUE_READ_VIEW_SCHEMA_VERSION,
                "source": "runtime_projection",
            },
        }
```

- [ ] **Step 5: Add the transitional route**

In `backend/routes/governance.py`, add the import:

```python
from services.review_queue_read_view_service import ReviewQueueReadViewService
```

Add the route after `get_review_queue`:

```python
@router.get("/review-queue-v2")
def get_review_queue_v2(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_REVIEW_QUEUE_READ)),
):
    return ReviewQueueReadViewService.list_items(db)
```

- [ ] **Step 6: Run targeted backend tests**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests\test_governance_analysis_events.py::test_governance_review_queue_v2_strips_bridge_fields_and_uses_runtime_status backend\tests\test_governance_analysis_events.py::test_governance_review_queue_v2_does_not_create_authority_records -q
```

Expected: both tests pass.

- [ ] **Step 7: Commit PR1 backend v2 service**

Run:

```powershell
git add backend/services/review_runtime_context_service.py backend/services/review_queue_read_view_service.py backend/routes/governance.py backend/tests/test_governance_analysis_events.py
git commit -m "feat: add transitional review queue v2 read view"
```

---

### Task 4: PR1 Document Transitional v2 and Retirement Target

**Files:**
- Modify: `docs/architecture/review-queue-projection-contract.md`
- Modify: `docs/architecture/validation-log-bridge-retirement.md`
- Modify: `backend/tests/test_runtime_authority_boundaries.py`

- [ ] **Step 1: Add a doc guard test**

In `backend/tests/test_runtime_authority_boundaries.py`, add:

```python
def test_review_queue_v2_contract_is_transitional_and_bridge_free():
    text = REVIEW_QUEUE_PROJECTION_CONTRACT.read_text(encoding="utf-8")

    assert "/api/governance/review-queue-v2" in text
    assert "transitional endpoint" in text
    assert "must not expose `legacy_bridge`" in text
    assert "canonical target is `/api/governance/review-queue`" in text
```

- [ ] **Step 2: Run the doc test to verify it fails**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests\test_runtime_authority_boundaries.py::test_review_queue_v2_contract_is_transitional_and_bridge_free -q
```

Expected: fail because the documentation text is not present.

- [ ] **Step 3: Update projection contract docs**

Add this section to `docs/architecture/review-queue-projection-contract.md`:

```markdown
## External Review Queue Read View v2

`GET /api/governance/review-queue-v2` is a transitional endpoint for
retiring Review Queue legacy bridge coupling. It is not the final canonical
URL. After frontend consumers switch and the legacy flat response is removed,
the canonical target is `/api/governance/review-queue`.

The v2 response may be assembled from the internal projection, but it must not
expose `legacy_bridge`, `bridge_status`, `bridge_status_source`,
`queue_status`, or legacy `review_item_id` as primary frontend fields.

The external item contract is:

```json
{
  "id": "runtime:pcf_runtime:AR-0001:RQ-0001",
  "runtime_ref": {
    "synthetic_bundle_id": "pcf_runtime",
    "analysis_run_id": "AR-0001",
    "queue_item_id": "RQ-0001",
    "initial_result_id": "IAR-0001"
  },
  "target": {
    "sub_id": 10,
    "activity_id": 55,
    "field_path": "activity_data.total_power",
    "field_label": null
  },
  "observation": {
    "field_path": "activity_data.total_power",
    "field_label": null,
    "raw_value": "12000",
    "normalized_value": "12000",
    "engine": "analysis_runtime",
    "decision": "numeric_outlier",
    "candidate_json": [],
    "confidence": 0.87,
    "ai_status": "not_run",
    "rfi_template_draft": null
  },
  "status": {
    "review_status": "HUMAN_CONFIRMED",
    "resolution_status": "RESOLVED",
    "source": "analysis_review_event_projection"
  },
  "actions": {
    "can_open_comparison": true,
    "can_request_evidence": false,
    "can_apply_result": false
  },
  "meta": {
    "schema_version": "review_queue_read.v2",
    "source": "runtime_projection"
  }
}
```
```

- [ ] **Step 4: Update bridge retirement docs**

Add this checklist to `docs/architecture/validation-log-bridge-retirement.md`:

```markdown
### Review Queue legacy bridge coupling retirement trigger

The legacy Review Queue flat response can be retired after all of these are
true:

1. Frontend Review Queue components consume `ReviewQueueViewItem`, not legacy
   `ReviewQueueItem` bridge fields.
2. Frontend comparison flow uses
   `GET /api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}/comparison`.
3. `GET /api/governance/review-queue-v2` has been promoted back to canonical
   `GET /api/governance/review-queue`.
4. No non-adapter frontend code reads `review_item_id`, `queue_status`,
   `bridge_status`, or `bridge_status_source`.
5. Tests prove `ValidationLog.status` cannot drive canonical review status,
   accepted-emission eligibility, or rollup eligibility.
```

- [ ] **Step 5: Run doc tests**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests\test_runtime_authority_boundaries.py -q
```

Expected: all runtime authority boundary tests pass.

- [ ] **Step 6: Commit PR1 docs**

Run:

```powershell
git add docs/architecture/review-queue-projection-contract.md docs/architecture/validation-log-bridge-retirement.md backend/tests/test_runtime_authority_boundaries.py
git commit -m "docs: define transitional review queue v2 contract"
```

---

### Task 5: PR2 Switch Frontend Adapter to v2

**Files:**
- Modify: `frontend/src/components/dashboard/reviewQueueApi.ts`
- Modify: `frontend/src/components/dashboard/reviewQueueModel.ts`
- Modify: `frontend/scripts/review-queue-model.test.cjs`

- [ ] **Step 1: Add failing v2 adapter test**

Append to `frontend/scripts/review-queue-model.test.cjs`:

```js
const {
  toReviewQueueViewItemFromV2,
} = moduleRef.exports;

const v2ViewItem = toReviewQueueViewItemFromV2({
  id: 'runtime:pcf_runtime:AR-0001:RQ-0001',
  runtime_ref: {
    synthetic_bundle_id: 'pcf_runtime',
    analysis_run_id: 'AR-0001',
    queue_item_id: 'RQ-0001',
    initial_result_id: 'IAR-0001',
  },
  target: {
    sub_id: 9001,
    activity_id: 55,
    field_path: 'activity_data.raw_input',
    field_label: 'Material',
  },
  observation: {
    field_path: 'activity_data.raw_input',
    field_label: 'Material',
    raw_value: 'synthetic-api-row',
    normalized_value: 'synthetic-api-row',
    engine: 'analysis_runtime',
    decision: 'evidence_required',
    candidate_json: [],
    confidence: 0.2,
    ai_status: 'not_run',
    rfi_template_draft: null,
  },
  status: {
    review_status: 'NEEDS_EVIDENCE',
    resolution_status: 'RFI_PENDING',
    source: 'analysis_review_event_projection',
  },
  actions: {
    can_open_comparison: true,
    can_request_evidence: true,
    can_apply_result: false,
  },
  meta: {
    schema_version: 'review_queue_read.v2',
    source: 'runtime_projection',
  },
});

assert.equal(v2ViewItem.item_key, 'runtime:pcf_runtime:AR-0001:RQ-0001');
assert.equal(v2ViewItem.runtime_ref.analysis_run_id, 'AR-0001');
assert.equal(v2ViewItem.runtime_ref.queue_item_id, 'RQ-0001');
assert.equal(v2ViewItem.status.review_status, 'NEEDS_EVIDENCE');
assert.equal(Object.hasOwn(v2ViewItem, 'bridge_status'), false);
```

- [ ] **Step 2: Run the test to verify it fails**

Run:

```powershell
cd frontend
npm run test:review-queue
```

Expected: fail because `toReviewQueueViewItemFromV2` is not exported.

- [ ] **Step 3: Add v2 response types and mapper**

In `frontend/src/components/dashboard/reviewQueueModel.ts`, add:

```ts
export interface ReviewQueueV2Item {
  id: string;
  runtime_ref: ReviewQueueRuntimeRef;
  target: {
    sub_id?: number;
    activity_id?: number;
    field_path: string;
    field_label?: string | null;
  };
  observation: {
    field_path: string;
    field_label?: string | null;
    raw_value: string | number;
    normalized_value?: string | number;
    engine: string;
    decision: string;
    candidate_json: ReviewCandidate[];
    confidence?: number;
    ai_status?: string;
    rfi_template_draft?: string | null;
  };
  status: ReviewQueueViewStatus & {
    source?: string;
  };
  actions?: {
    can_open_comparison?: boolean;
    can_request_evidence?: boolean;
    can_apply_result?: boolean;
  };
  meta: {
    schema_version: string;
    source: string;
  };
}

export function toReviewQueueViewItemFromV2(item: ReviewQueueV2Item): ReviewQueueViewItem {
  return {
    item_key: item.id,
    sub_id: item.target.sub_id,
    field_path: item.target.field_path || item.observation.field_path,
    field_label: item.target.field_label || item.observation.field_label || undefined,
    raw_value: item.observation.raw_value,
    normalized_value: item.observation.normalized_value,
    engine: item.observation.engine,
    decision: item.observation.decision,
    candidate_json: item.observation.candidate_json || [],
    confidence: item.observation.confidence,
    ai_status: item.observation.ai_status,
    admin_action: item.actions?.can_request_evidence ? 'request_evidence' : 'direct_confirm',
    status: {
      review_status: item.status.review_status,
      resolution_status: item.status.resolution_status,
    },
    runtime_ref: item.runtime_ref,
    rfi_template_draft: item.observation.rfi_template_draft,
  };
}
```

- [ ] **Step 4: Switch the API adapter source to v2**

In `frontend/src/components/dashboard/reviewQueueApi.ts`, change to:

```ts
import apiClient from '@/lib/api';
import {
  ReviewQueueItem,
  ReviewQueueV2Item,
  ReviewQueueViewItem,
  toReviewQueueViewItem,
  toReviewQueueViewItemFromV2,
} from './reviewQueueModel';

interface LegacyReviewQueueResponse {
  items: ReviewQueueItem[];
}

interface ReviewQueueV2Response {
  items: ReviewQueueV2Item[];
}

export async function fetchLegacyReviewQueueViewItems(): Promise<ReviewQueueViewItem[]> {
  const response = await apiClient.get<LegacyReviewQueueResponse>('/api/governance/review-queue');
  return response.data.items.map(toReviewQueueViewItem);
}

export async function fetchReviewQueueViewItems(): Promise<ReviewQueueViewItem[]> {
  const response = await apiClient.get<ReviewQueueV2Response>('/api/governance/review-queue-v2');
  return response.data.items.map(toReviewQueueViewItemFromV2);
}
```

- [ ] **Step 5: Run frontend tests and typecheck**

Run:

```powershell
cd frontend
npm run test:review-queue
npx tsc --noEmit
```

Expected: test passes and TypeScript exits with code 0.

- [ ] **Step 6: Commit frontend v2 switch**

Run:

```powershell
git add frontend/src/components/dashboard/reviewQueueApi.ts frontend/src/components/dashboard/reviewQueueModel.ts frontend/scripts/review-queue-model.test.cjs
git commit -m "feat: switch review queue adapter to v2 read view"
```

---

### Task 6: PR2 Add Runtime Comparison Fetching Hook

**Files:**
- Modify: `frontend/src/components/dashboard/reviewQueueApi.ts`
- Modify: `frontend/src/components/dashboard/reviewQueueModel.ts`
- Modify: `frontend/scripts/review-queue-model.test.cjs`

- [ ] **Step 1: Add failing route-builder test**

Append to `frontend/scripts/review-queue-model.test.cjs`:

```js
const {
  buildRuntimeComparisonPath,
} = moduleRef.exports;

assert.equal(
  buildRuntimeComparisonPath(v2ViewItem),
  '/api/analysis-runs/AR-0001/review-queue/RQ-0001/comparison',
);
assert.equal(
  buildRuntimeComparisonPath({
    ...v2ViewItem,
    runtime_ref: {},
  }),
  undefined,
);
```

- [ ] **Step 2: Run the test to verify it fails**

Run:

```powershell
cd frontend
npm run test:review-queue
```

Expected: fail because `buildRuntimeComparisonPath` is not exported.

- [ ] **Step 3: Add runtime comparison path builder**

In `frontend/src/components/dashboard/reviewQueueModel.ts`, add:

```ts
export function buildRuntimeComparisonPath(item: ReviewQueueViewItem) {
  const analysisRunId = item.runtime_ref.analysis_run_id;
  const queueItemId = item.runtime_ref.queue_item_id;
  if (!analysisRunId || !queueItemId) {
    return undefined;
  }
  return `/api/analysis-runs/${analysisRunId}/review-queue/${queueItemId}/comparison`;
}
```

- [ ] **Step 4: Add runtime comparison fetcher**

In `frontend/src/components/dashboard/reviewQueueApi.ts`, add:

```ts
import {
  AnalysisComparison,
  buildRuntimeComparisonPath,
} from './reviewQueueModel';
```

Then add:

```ts
export async function fetchRuntimeReviewQueueComparison(
  item: ReviewQueueViewItem,
): Promise<AnalysisComparison | undefined> {
  const path = buildRuntimeComparisonPath(item);
  if (!path) {
    return undefined;
  }
  const response = await apiClient.get<AnalysisComparison>(path);
  return response.data;
}
```

- [ ] **Step 5: Run frontend tests and typecheck**

Run:

```powershell
cd frontend
npm run test:review-queue
npx tsc --noEmit
```

Expected: test passes and TypeScript exits with code 0.

- [ ] **Step 6: Commit runtime comparison helper**

Run:

```powershell
git add frontend/src/components/dashboard/reviewQueueApi.ts frontend/src/components/dashboard/reviewQueueModel.ts frontend/scripts/review-queue-model.test.cjs
git commit -m "feat: add runtime review comparison adapter"
```

---

### Task 7: PR3 Deprecate Legacy Governance Review Queue Surface

**Files:**
- Modify: `backend/routes/governance.py`
- Modify: `backend/tests/test_governance_analysis_events.py`
- Modify: `docs/architecture/validation-log-bridge-retirement.md`

- [ ] **Step 1: Add failing deprecation header test**

Add this to `backend/tests/test_governance_analysis_events.py`:

```python
def test_legacy_governance_review_queue_routes_are_marked_transitional():
    session = make_session()
    create_pcf_runtime_submission(session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = fake_buyer_user
    client = TestClient(app)

    response = client.get("/api/governance/review-queue")

    assert response.status_code == 200
    assert response.headers["Deprecation"] == "true"
    assert response.headers["X-Replaced-By"] == "/api/governance/review-queue-v2"
```

- [ ] **Step 2: Run the test to verify it fails**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests\test_governance_analysis_events.py::test_legacy_governance_review_queue_routes_are_marked_transitional -q
```

Expected: fail because headers are absent.

- [ ] **Step 3: Add deprecation headers to legacy route**

In `backend/routes/governance.py`, import `Response`:

```python
from fastapi import APIRouter, Depends, HTTPException, Response
```

Change `get_review_queue`:

```python
@router.get("/review-queue")
def get_review_queue(
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_action(Action.GOVERNANCE_REVIEW_QUEUE_READ)),
):
    response.headers["Deprecation"] = "true"
    response.headers["X-Replaced-By"] = "/api/governance/review-queue-v2"
    return {"items": ReviewQueueService.list_review_items(db)}
```

- [ ] **Step 4: Run targeted backend test**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests\test_governance_analysis_events.py::test_legacy_governance_review_queue_routes_are_marked_transitional -q
```

Expected: test passes.

- [ ] **Step 5: Document final endpoint rename policy**

Append to `docs/architecture/validation-log-bridge-retirement.md`:

```markdown
### Review Queue endpoint rename policy

`/api/governance/review-queue-v2` is temporary. The final state is:

- `/api/governance/review-queue` returns the bridge-free Review Queue read view.
- the legacy flat response is removed.
- `/api/governance/review-queue-v2` is deleted after one release window or after
  all local consumers and tests use the canonical path.

The project should not keep `-v2` as a permanent route suffix.
```

- [ ] **Step 6: Commit deprecation marker**

Run:

```powershell
git add backend/routes/governance.py backend/tests/test_governance_analysis_events.py docs/architecture/validation-log-bridge-retirement.md
git commit -m "chore: mark legacy review queue route transitional"
```

---

### Task 8: Final Verification

**Files:**
- No planned edits.

- [ ] **Step 1: Run targeted backend tests**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests\test_governance_analysis_events.py backend\tests\test_review_queue_projection_service.py backend\tests\test_runtime_authority_boundaries.py -q
```

Expected: all targeted backend tests pass.

- [ ] **Step 2: Run full backend tests**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest backend\tests -q
```

Expected: backend tests pass.

- [ ] **Step 3: Run frontend tests and typecheck**

Run:

```powershell
cd frontend
npm run test:review-queue
npx tsc --noEmit
```

Expected: test passes and TypeScript exits with code 0.

- [ ] **Step 4: Run tools tests separately**

Run:

```powershell
$env:PYTHONPATH='backend;.'
python -m pytest tools\tests -q
```

Expected: tools tests pass. Keep backend and tools test suites separate unless the existing test-order pollution in `tools/tests/test_review_transition_rules.py` has been fixed.

- [ ] **Step 5: Check git diff**

Run:

```powershell
git status --short
git diff --stat
```

Expected: only intended files changed.

---

## Self-Review

- Spec coverage: The plan covers PR0 contract discovery, PR1 transitional backend v2, PR2 frontend v2 switch plus runtime comparison path, PR3 legacy deprecation and endpoint rename policy.
- Scope check: It intentionally excludes general Read View catalogs, materialized projection tables, and receipt/event audit changes.
- Placeholder scan: The plan uses concrete files, concrete test names, concrete commands, and concrete expected outcomes.
- Type consistency: Frontend raw legacy type remains `ReviewQueueItem`; component-facing type is `ReviewQueueViewItem`; backend external schema version is `review_queue_read.v2`.
