# Analysis Runtime DB-Only Plan

**Goal:** Remove artifact fallback from `/api/analysis-runs` so runtime analysis
routes are DB-only.

**Architecture:** `/api/analysis-runs` is the runtime authority surface and uses
`AnalysisDbReadService` plus `AnalysisReviewCommandService`. Artifact replay
remains available through `/api/replay/analysis-runs`, backed by
`AnalysisArtifactService`. This PR retires the runtime route fallback, not the
artifact service.

## Scope

- Make `/api/analysis-runs` read dependencies DB-only.
- Make `/api/analysis-runs` write dependencies DB command-only.
- Keep `/api/replay/analysis-runs` artifact-backed.
- Keep `ANALYSIS_ARTIFACT_WRITE_MODE=replay|test` for replay writes.
- Move artifact route tests to the replay prefix.
- Retire `backend/routes/analysis_runs.py:ANALYSIS_READ_SOURCE=artifact` in the
  deletion registry.

## Non-Goals

- Do not delete `AnalysisArtifactService`.
- Do not rename or rebuild artifact import/export tooling.
- Do not change DB review command semantics.
- Do not touch `ValidationLog`, `AuditLog`, or `DecisionReceipt`.
- Do not introduce ActionGatePolicy or a policy catalog.

## Verification

- `backend/tests/test_analysis_artifact_service.py`
- `backend/tests/test_runtime_authority_deletion_candidates_doc.py`
- full backend `pytest`
