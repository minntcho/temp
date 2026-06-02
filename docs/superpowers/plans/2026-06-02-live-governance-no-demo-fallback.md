# Live Governance No Demo Fallback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent the live governance dashboard from showing demo submission rows when the live API has no rows.

**Architecture:** Extract the governance row-selection decision into a pure model helper. `GovernanceDashboard` remains responsible for fetching and rendering, while the helper owns the live-vs-inspection rule: live mode returns API rows or empty rows; inspection mode appends demo rows.

**Tech Stack:** Next.js client components, React Query, TypeScript, Node script tests using `typescript.transpileModule`.

---

## File Structure

- Create `frontend/src/components/dashboard/governanceDashboardModel.ts`: pure row resolver for governance dashboard rows.
- Create `frontend/scripts/governance-dashboard-model.test.cjs`: tests for live empty rows, live API rows, and inspection demo rows.
- Modify `frontend/src/components/dashboard/GovernanceDashboard.tsx`: use the resolver instead of inline demo fallback logic.
- Modify `frontend/package.json`: add `test:governance-dashboard`.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: document that live governance no longer displays demo rows when API data is missing.

## Tasks

### Task 1: Governance Row Resolver RED

**Files:**
- Create: `frontend/scripts/governance-dashboard-model.test.cjs`
- Modify: `frontend/package.json`

- [ ] **Step 1: Write the failing test**

```javascript
const liveEmpty = resolveVisibleGovernanceSubmissions({
  submissions: [],
  demoSubmissions,
  showInspectionData: false,
});

assert.equal(liveEmpty.visibleSubmissions.length, 0);
assert.equal(liveEmpty.source, 'empty');
assert.equal(liveEmpty.isUsingDemoRows, false);
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend; npm run test:governance-dashboard`

Expected: FAIL because `frontend/src/components/dashboard/governanceDashboardModel.ts` does not exist yet.

### Task 2: Governance Row Resolver GREEN

**Files:**
- Create: `frontend/src/components/dashboard/governanceDashboardModel.ts`

- [ ] **Step 1: Write minimal implementation**

```typescript
export function resolveVisibleGovernanceSubmissions<T extends { __demo?: boolean }>({
  submissions,
  demoSubmissions,
  showInspectionData,
}: {
  submissions?: T[] | null;
  demoSubmissions: T[];
  showInspectionData: boolean;
}) {
  const apiRows = submissions ?? [];
  if (showInspectionData) {
    const visibleSubmissions = [...apiRows, ...demoSubmissions];
    return { visibleSubmissions, source: 'inspection', isUsingDemoRows: demoSubmissions.length > 0 };
  }
  if (apiRows.length > 0) {
    return { visibleSubmissions: apiRows, source: 'api', isUsingDemoRows: false };
  }
  return { visibleSubmissions: [], source: 'empty', isUsingDemoRows: false };
}
```

- [ ] **Step 2: Run test to verify it passes**

Run: `cd frontend; npm run test:governance-dashboard`

Expected: PASS with `governance dashboard model tests passed`.

### Task 3: Wire Dashboard

**Files:**
- Modify: `frontend/src/components/dashboard/GovernanceDashboard.tsx`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Replace inline fallback logic**

```typescript
const { visibleSubmissions, isUsingDemoRows } = resolveVisibleGovernanceSubmissions({
  submissions,
  demoSubmissions: DEMO_SUBMISSIONS,
  showInspectionData,
});
```

- [ ] **Step 2: Run focused frontend checks**

Run:

```powershell
cd frontend
npm run test:governance-dashboard
npm run test:dashboard-mode
npx tsc --noEmit
npm run build
```

Expected: all commands exit `0`.

### Task 4: Publish PR

**Files:**
- All modified files from Tasks 1-3.

- [ ] **Step 1: Inspect diff**

Run: `git status -sb; git diff --stat; git diff --check`

- [ ] **Step 2: Commit**

```powershell
git add docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-live-governance-no-demo-fallback.md frontend/package.json frontend/scripts/governance-dashboard-model.test.cjs frontend/src/components/dashboard/GovernanceDashboard.tsx frontend/src/components/dashboard/governanceDashboardModel.ts
git commit -m "feat: stop live governance demo fallback"
```

- [ ] **Step 3: Push and open draft PR**

```powershell
git push -u origin codex/live-governance-no-demo-fallback
```

Create a draft PR titled `[codex] stop live governance demo fallback`.
