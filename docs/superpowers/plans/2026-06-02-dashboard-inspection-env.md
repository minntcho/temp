# Dashboard Inspection Env Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the dashboard's hard-coded inspection mode with an explicit public environment flag so live mode is the default.

**Architecture:** Add a small frontend helper that parses `NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE`. The dashboard page uses that helper instead of `const inspectionMode = true`, so demo/fallback inspection data must be enabled intentionally. Docker build wiring exposes the new public env value for containerized frontend builds.

**Tech Stack:** Next.js frontend, TypeScript helper, Node CJS script tests with TypeScript transpilation, Docker build args.

---

## File Structure

- Create `frontend/src/components/dashboard/dashboardMode.ts`: parses public dashboard mode env values.
- Create `frontend/scripts/dashboard-mode.test.cjs`: validates default false, true aliases, and false aliases.
- Modify `frontend/package.json`: add `test:dashboard-mode`.
- Modify `frontend/src/app/dashboard/page.tsx`: use the helper instead of a hard-coded boolean.
- Modify `frontend/Dockerfile`: pass `NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE` through build/runtime env.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: document that inspection/demo mode is opt-in.

### Task 1: Write Failing Env Parser Test

**Files:**
- Create: `frontend/scripts/dashboard-mode.test.cjs`
- Modify: `frontend/package.json`

- [ ] **Step 1: Add the test script**

Create `frontend/scripts/dashboard-mode.test.cjs`:

```js
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const sourcePath = path.join(
  __dirname,
  '..',
  'src',
  'components',
  'dashboard',
  'dashboardMode.ts',
);

const source = fs.readFileSync(sourcePath, 'utf8');
const transpiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2020,
  },
});

const moduleRef = { exports: {} };
const context = {
  exports: moduleRef.exports,
  module: moduleRef,
  require,
  console,
  process: { env: {} },
};
vm.runInNewContext(transpiled.outputText, context, { filename: sourcePath });

const { isDashboardInspectionModeEnabled } = moduleRef.exports;

assert.equal(isDashboardInspectionModeEnabled({}), false);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: 'true' }), true);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: '1' }), true);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: 'yes' }), true);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: 'false' }), false);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: '0' }), false);
assert.equal(isDashboardInspectionModeEnabled({ NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: 'unexpected' }), false);

console.log('dashboard mode tests passed');
```

- [ ] **Step 2: Add npm script**

Add this line to `frontend/package.json` scripts:

```json
"test:dashboard-mode": "node scripts/dashboard-mode.test.cjs"
```

- [ ] **Step 3: Run RED**

Run: `npm run test:dashboard-mode`

Expected: FAIL because `frontend/src/components/dashboard/dashboardMode.ts` does not exist.

### Task 2: Implement Env Helper And Wire Dashboard

**Files:**
- Create: `frontend/src/components/dashboard/dashboardMode.ts`
- Modify: `frontend/src/app/dashboard/page.tsx`
- Modify: `frontend/Dockerfile`

- [ ] **Step 1: Add helper**

Create `frontend/src/components/dashboard/dashboardMode.ts`:

```ts
export type DashboardEnv = {
  NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE?: string;
};

const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);

export function isDashboardInspectionModeEnabled(env: DashboardEnv = process.env): boolean {
  const rawValue = env.NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE;
  if (!rawValue) {
    return false;
  }
  return TRUE_VALUES.has(rawValue.trim().toLowerCase());
}
```

- [ ] **Step 2: Wire dashboard page**

In `frontend/src/app/dashboard/page.tsx`, import and use the helper:

```ts
import { isDashboardInspectionModeEnabled } from '@/components/dashboard/dashboardMode';
```

Replace:

```ts
const inspectionMode = true;
```

with:

```ts
const inspectionMode = isDashboardInspectionModeEnabled();
```

- [ ] **Step 3: Wire Docker public env**

In `frontend/Dockerfile`, add:

```dockerfile
ARG NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=false
ENV NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=${NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE}
```

- [ ] **Step 4: Run GREEN**

Run: `npm run test:dashboard-mode`

Expected: PASS.

### Task 3: Document The Mode

**Files:**
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add dashboard inspection mode note**

Add a short note explaining:

```text
Dashboard inspection/demo mode is opt-in through NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=true.
Live mode is the default so demo fallback data does not silently mask missing backend wiring.
```

### Task 4: Verification And PR

**Files:**
- All changed files

- [ ] **Step 1: Run targeted frontend checks**

Run:

```powershell
npm run test:dashboard-mode
npm run test:review-queue
npx tsc --noEmit
```

Expected: PASS.

- [ ] **Step 2: Run frontend build**

Run: `npm run build`

Expected: PASS.

- [ ] **Step 3: Inspect diff**

Run: `git diff --stat` and `git diff --check`

Expected: helper, one test script, package script, dashboard page, Dockerfile, docs, and plan; no whitespace errors.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/dashboard/dashboardMode.ts frontend/scripts/dashboard-mode.test.cjs frontend/package.json frontend/Dockerfile frontend/src/app/dashboard/page.tsx docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-dashboard-inspection-env.md
git commit -m "feat: gate dashboard inspection mode"
```

- [ ] **Step 5: Push and open draft PR**

Push branch `codex/dashboard-inspection-env` and open a draft PR against `main`.
