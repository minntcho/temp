# Dashboard Env Inline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ensure `NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE` is directly referenced from the dashboard client component so Next.js can inline it into the browser bundle.

**Architecture:** Keep `dashboardMode.ts` as the testable parser. Change only the dashboard page call site so it passes an explicit env object whose value is `process.env.NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE`.

**Tech Stack:** Next.js client component, TypeScript, Node script tests.

---

## File Structure

- Create `frontend/scripts/dashboard-page-env.test.cjs`: source-level regression test for direct `NEXT_PUBLIC_*` usage in the dashboard page.
- Modify `frontend/package.json`: add `test:dashboard-page-env`.
- Modify `frontend/src/app/dashboard/page.tsx`: pass an explicit env object to `isDashboardInspectionModeEnabled`.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: document the client bundle inline requirement.

## Tasks

### Task 1: RED Test

**Files:**
- Create: `frontend/scripts/dashboard-page-env.test.cjs`
- Modify: `frontend/package.json`

- [ ] **Step 1: Write failing test**

```javascript
assert.doesNotMatch(pageSource, /isDashboardInspectionModeEnabled\(\s*\)/);
assert.match(pageSource, /NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE:\s*process\.env\.NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE/);
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend; npm run test:dashboard-page-env`

Expected: FAIL because the dashboard page currently calls `isDashboardInspectionModeEnabled()` without an explicit env object.

### Task 2: GREEN Implementation

**Files:**
- Modify: `frontend/src/app/dashboard/page.tsx`

- [ ] **Step 1: Pass explicit public env**

```typescript
const inspectionMode = isDashboardInspectionModeEnabled({
  NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: process.env.NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE,
});
```

- [ ] **Step 2: Run focused frontend checks**

Run:

```powershell
cd frontend
npm run test:dashboard-page-env
npm run test:dashboard-mode
npx tsc --noEmit
npm run build
```

Expected: all commands exit `0`.

### Task 3: Publish PR

**Files:**
- Modified files from Tasks 1-2.

- [ ] **Step 1: Inspect diff**

Run: `git status -sb; git diff --stat; git diff --check`

- [ ] **Step 2: Commit**

```powershell
git add frontend/src/app/dashboard/page.tsx frontend/scripts/dashboard-page-env.test.cjs frontend/package.json docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-dashboard-env-inline.md
git commit -m "fix dashboard inspection env inline"
```

- [ ] **Step 3: Push and open draft PR**

```powershell
git push -u origin codex/fix-dashboard-env-inline
```

Create a draft PR titled `fix dashboard inspection env inline`.
