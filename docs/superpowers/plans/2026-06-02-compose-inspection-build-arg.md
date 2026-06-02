# Compose Inspection Build Arg Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ensure Docker Compose passes `NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE` into the frontend image build so inspection builds are explicit and live mode remains the default.

**Architecture:** Keep `frontend/Dockerfile` as the build-time receiver for public Next.js env values. Add the Compose build arg at the `frontend` service only, using a `false` default so normal Compose runs build a live dashboard unless the operator explicitly opts into inspection mode.

**Tech Stack:** Docker Compose, Next.js public build env, Node script tests.

---

## File Structure

- Create `frontend/scripts/compose-inspection-build-arg.test.cjs`: source-level regression test for the frontend Compose build arg and Dockerfile receiver.
- Modify `frontend/package.json`: add `test:compose-inspection-build-arg`.
- Modify `docker-compose.yml`: pass `NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE` through the frontend build args with a false default.
- Modify `docs/architecture/runtime-authority-transition-plan.md`: document the Compose build arg path for explicit inspection builds.

## Tasks

### Task 1: RED Test

**Files:**
- Create: `frontend/scripts/compose-inspection-build-arg.test.cjs`
- Modify: `frontend/package.json`

- [ ] **Step 1: Write failing test**

Verify the frontend service block contains:

```text
NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=${NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE:-false}
```

Also verify `frontend/Dockerfile` accepts and exports that arg for the Next.js build.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend; npm run test:compose-inspection-build-arg`

Expected: FAIL because the frontend Compose build args currently pass `NEXT_PUBLIC_API_URL` only.

### Task 2: GREEN Implementation

**Files:**
- Modify: `docker-compose.yml`
- Modify: `docs/architecture/runtime-authority-transition-plan.md`

- [ ] **Step 1: Add frontend Compose build arg**

```yaml
args:
  - NEXT_PUBLIC_API_URL=http://localhost:8080
  - NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=${NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE:-false}
```

- [ ] **Step 2: Document explicit Compose inspection builds**

State that Compose defaults to live mode and only builds inspection fallback behavior when `NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=true` is set in the Compose environment.

### Task 3: Verify and Publish PR

**Files:**
- Modified files from Tasks 1-2.

- [ ] **Step 1: Run focused checks**

```powershell
cd frontend
npm run test:compose-inspection-build-arg
npm run test:dashboard-page-env
npm run test:dashboard-mode
npx tsc --noEmit
npm run build
```

Also run `docker compose config` from the repo root to verify Compose interpolation.

- [ ] **Step 2: Commit**

```powershell
git add docker-compose.yml frontend/package.json frontend/scripts/compose-inspection-build-arg.test.cjs docs/architecture/runtime-authority-transition-plan.md docs/superpowers/plans/2026-06-02-compose-inspection-build-arg.md
git commit -m "add compose inspection build arg"
```

- [ ] **Step 3: Push and open draft PR**

```powershell
git push -u origin codex/add-compose-inspection-build-arg
```

Create a draft PR titled `add compose inspection build arg`.
