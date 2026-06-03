# Analysis Replay Route Split Plan

**Goal:** Add an explicit analysis artifact replay route before retiring the
legacy `ANALYSIS_READ_SOURCE=artifact` switch under runtime analysis routes.

**Architecture:** Runtime analysis routes remain under `/api/analysis-runs` and
default to DB-backed authority. Artifact access moves toward an explicit replay
surface under `/api/replay/analysis-runs`. The legacy env-gated artifact path is
kept for compatibility and is not deleted in this PR.

## Scope

- Add `/api/replay/analysis-runs` read routes backed by `AnalysisArtifactService`.
- Add replay write routes that still require `ANALYSIS_ARTIFACT_WRITE_MODE=replay|test`.
- Keep `/api/analysis-runs` runtime routes DB-backed by default.
- Keep legacy `ANALYSIS_ACCESS_MODE=legacy` plus `ANALYSIS_READ_SOURCE=artifact`.
- Update retirement docs so Wave 3 is marked started, not retired.

## Non-Goals

- Do not delete `AnalysisArtifactService`.
- Do not delete `ANALYSIS_READ_SOURCE=artifact`.
- Do not move artifact import/export tooling.
- Do not change runtime DB review command semantics.
- Do not touch `ValidationLog` or `AuditLog`.

## Verification

- `backend/tests/test_analysis_artifact_service.py`
- `backend/tests/test_runtime_authority_deletion_candidates_doc.py`
- full backend `pytest`
