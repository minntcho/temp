# Auth Ready Dashboard Redirect Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make live frontend routing wait for auth token hydration before sending unauthenticated users to `/login`, while keeping explicit dashboard inspection mode as the only demo bypass.

**Architecture:** Extract pure auth token and redirect decisions into `authModel.ts` so the behavior can be tested without a React renderer. `AuthProvider` owns browser storage and readiness state; root and dashboard pages consume the ready state and call `router.replace()` only after the model selects a target.

**Tech Stack:** Next.js client components, React context, TypeScript, Node script tests using `typescript.transpileModule`.

---

## File Structure

- Create `frontend/src/components/auth/authModel.ts`: pure `User` type, JWT payload decoding, root redirect decision, and dashboard redirect decision.
- Modify `frontend/src/components/auth/AuthProvider.tsx`: hydrate auth state through `decodeAuthToken()`, expose `isReady`, and keep token storage side effects in the provider.
- Modify `frontend/src/app/page.tsx`: replace client-side `redirect()` calls with readiness-aware `router.replace()`.
- Modify `frontend/src/app/dashboard/page.tsx`: redirect live unauthenticated users only after auth readiness; inspection mode remains a visible bypass.
- Create `frontend/scripts/auth-model.test.cjs`: script-level tests for token decoding and redirect decisions.
- Modify `frontend/package.json`: add `test:auth-model`.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: document that live dashboard mode no longer masks unauthenticated routing gaps.

## Tasks

### Task 1: Auth Model RED

**Files:**
- Create: `frontend/scripts/auth-model.test.cjs`
- Modify: `frontend/package.json`

- [ ] **Step 1: Write the failing test**

```javascript
const { decodeAuthToken, resolveRootRedirect, resolveDashboardRedirect } = moduleRef.exports;

assert.deepEqual(decodeAuthToken(buildToken({ sub: 'admin@lges.com', tier_level: 0, company_id: 1 })), {
  email: 'admin@lges.com',
  tier_level: 0,
  company_id: 1,
});
assert.equal(resolveRootRedirect(null, false), null);
assert.equal(resolveRootRedirect(null, true), '/login');
assert.equal(resolveDashboardRedirect({ user: null, isReady: true, inspectionMode: false }), '/login');
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend; npm run test:auth-model`

Expected: FAIL because `frontend/src/components/auth/authModel.ts` does not exist yet.

### Task 2: Auth Model GREEN

**Files:**
- Create: `frontend/src/components/auth/authModel.ts`

- [ ] **Step 1: Write minimal implementation**

```typescript
export interface User {
  email: string;
  tier_level: number;
  company_id: number;
}

export function decodeAuthToken(token: string): User | null {
  const payloadSegment = token.split('.')[1];
  if (!payloadSegment) return null;

  try {
    const normalized = payloadSegment.replace(/-/g, '+').replace(/_/g, '/');
    const padded = normalized.padEnd(normalized.length + ((4 - (normalized.length % 4)) % 4), '=');
    const payload = JSON.parse(atob(padded));
    if (typeof payload.sub !== 'string') return null;
    if (typeof payload.tier_level !== 'number') return null;
    if (typeof payload.company_id !== 'number') return null;
    return { email: payload.sub, tier_level: payload.tier_level, company_id: payload.company_id };
  } catch {
    return null;
  }
}
```

- [ ] **Step 2: Run test to verify it passes**

Run: `cd frontend; npm run test:auth-model`

Expected: PASS with `auth model tests passed`.

### Task 3: Wire Auth Readiness

**Files:**
- Modify: `frontend/src/components/auth/AuthProvider.tsx`
- Modify: `frontend/src/app/page.tsx`
- Modify: `frontend/src/app/dashboard/page.tsx`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Update provider and pages**

```typescript
const { user, isReady } = useAuth();
const target = resolveRootRedirect(user, isReady);
if (target) router.replace(target);
```

- [ ] **Step 2: Run focused frontend checks**

Run:

```powershell
cd frontend
npm run test:auth-model
npm run test:dashboard-mode
npx tsc --noEmit
npm run build
```

Expected: all commands exit `0`.

### Task 4: Publish PR

**Files:**
- All modified files from Tasks 1-3.

- [ ] **Step 1: Inspect diff**

Run: `git status -sb; git diff --stat`

- [ ] **Step 2: Commit**

```powershell
git add frontend/src/components/auth/authModel.ts frontend/scripts/auth-model.test.cjs frontend/package.json frontend/src/components/auth/AuthProvider.tsx frontend/src/app/page.tsx frontend/src/app/dashboard/page.tsx docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-auth-ready-dashboard-redirect.md
git commit -m "feat: add auth-ready dashboard redirect"
```

- [ ] **Step 3: Push and open draft PR**

```powershell
git push -u origin codex/auth-ready-redirect
```

Create a draft PR titled `[codex] add auth-ready dashboard redirect`.
