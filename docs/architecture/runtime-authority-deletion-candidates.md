# Runtime Authority Deletion Candidates

This registry tracks old paths that remain after runtime authority cutover. A row in this file is not a delete command. It is a named retirement condition with tests that must stay green before deletion.

## Rules

- Keep generator artifact production unless a separate generator contract replaces it.
- Keep replay/demo readers only behind explicit legacy or replay modes.
- Keep bridge objects only while a named consumer still needs them.
- Delete only after the protecting tests listed in the row are green.

## Retirement Waves

This section records deletion order, not permission to delete. A wave can start
only when each row's delete condition is satisfied and protecting tests are
green. A wave is not a blanket deletion PR; only satisfied candidates move to
retired.

### Wave 1: Orphan/reference cleanup

Status: started.

- `backend/database/triggers.sql` -> retired in PR10.

### Wave 2: Decision receipt and audit mirror preparation

Status: AuditLog retired.

- `database.models.AuditLog` -> retired.
- AuditTrail-only verify/read authority is pinned by tests.
- `audit_logs` is dropped by an explicit Alembic retirement migration.

### Wave 3: Replay/artifact route split

Status: runtime fallback retired; do not delete yet.

- `backend/services/analysis_artifact_service.py`
- `DB-imported synthetic analysis projection bundles`
- `/api/replay/analysis-runs` is the explicit artifact replay surface.
- `backend/routes/analysis_replay.py` owns the explicit artifact replay route.
- `/api/analysis-runs` is DB-only.
- `backend/routes/analysis_runs.py` no longer imports `AnalysisArtifactService`.
- `ANALYSIS_READ_SOURCE=artifact` runtime fallback is retired.

DB-imported synthetic analysis projection bundles are transitional fixture and
import-verification state. They are not live runtime authority and are not
returned by `/api/analysis-runs` by default. They remain inspectable only when
an explicit bundle override selects the non-default bundle.

Delete `backend/services/analysis_artifact_service.py` only after replay,
import, and export ownership move to replacement artifact services.

### Wave 4: ValidationLog bridge retirement

Status: direct link storage started; do not delete yet. The canonical review
queue read is promoted.

- `database.models.ValidationLog`
- `database.models.SubmissionAnalysisQueueLink`
- `backend/services/review_runtime_context_service.py:ValidationLog-backed context adapter`
- `backend/services/review_queue_service.py:ValidationLog bridge writer`
- `backend/services/review_queue_projection_service.py:ValidationLog legacy flat adapter`

Delete only after review queue and X-resolution read direct runtime
associations. `ReviewRuntimeContextService` now owns accepted-emission and
governance link-only context, prefers `SubmissionAnalysisQueueLink` for
submission-level lookup, routes integrity review trace through the same
boundary, and keeps `ValidationLog` fallback for legacy rows and legacy review
item id compatibility. New
X-resolution material tasks store packet input snapshots and runtime task
creation now reads review items directly. X-resolution packet reads now require
stored snapshots instead of reconstructing legacy bridge payloads. Governance
review queue runtime status overlay also resolves through
`ReviewRuntimeContextService`, and `ReviewQueueProjectionService` can project
direct runtime links from analysis runtime rows. The canonical governance review queue route returns the bridge-free read view; the projection-level legacy flat adapter is fixture/compatibility-only, and legacy bridge status fields remain isolated behind `ReviewQueueProjectionService`.
ValidationLog deletion also waits until
committed payload trace identity no longer depends on `validation_log_ids`.
The target projection split is documented in
`docs/architecture/review-queue-projection-contract.md`, and the current responsibility split is documented in
`docs/architecture/validation-log-bridge-retirement.md`,
`docs/superpowers/plans/2026-06-03-review-trace-identity-contract.md`, and
`docs/architecture/review-runtime-context.md`.

### Wave 5: Legacy schema bootstrap removal

Status: do not delete yet.

- `backend/database/connection.py:init_triggers`
- `SCHEMA_BOOTSTRAP_MODE=legacy`

Remove only after CI, deployment, and local development prove migrations or
out-of-process bootstrap are stable. Shrink `init_triggers` only after trigger
bootstrap moves to a deployment-owned migration or explicit startup service.

## Candidates

| Candidate | Current role | Keep reason | Delete condition | Protecting tests |
|---|---|---|---|---|
| `backend/database/connection.py:init_triggers` | Startup compatibility wrapper around installed WORM triggers. | `schema_bootstrap_service` still calls this wrapper. | Inline wrapper can shrink only after trigger bootstrap moves to a deployment-owned migration or explicit startup service. | `backend/tests/test_schema_bootstrap_service.py`, `backend/tests/test_worm_trigger_service.py` |
| `backend/services/analysis_artifact_service.py` | Artifact replay reader/writer service. | Preserves generator contract and replay workflows behind `backend/routes/analysis_replay.py`. | Delete only after replay, import, and export ownership move to replacement artifact services. | `backend/tests/test_analysis_artifact_service.py`, `backend/tests/test_runtime_authority_boundaries.py` |
| `DB-imported synthetic analysis projection bundles` | Analysis runtime-table rows imported from generated analysis artifacts under their manifest bundle id. | Preserves import verification, fixture replay, and migration audit evidence; this state is not live runtime authority and is not returned by `/api/analysis-runs` by default. | Delete or replace after replay/import/export ownership no longer needs DB-imported synthetic analysis projections; until then, keep them out of live reads except through an explicit bundle override. | `backend/tests/test_analysis_runtime_bundle_default.py`, `backend/tests/test_analysis_artifact_importer.py`, `backend/tests/test_runtime_authority_deletion_candidates_doc.py` |
| `database.models.SubmissionAnalysisQueueLink` | Direct PCF submission/activity to analysis queue link storage behind `ReviewRuntimeContextService`. | Link-only consumers need direct association storage before `ValidationLog` can be retired. | Keep as the replacement association; do not expose it outside the context boundary. | `backend/tests/test_review_runtime_context_service.py`, `backend/tests/test_runtime_authority_boundaries.py` |
| `backend/services/review_runtime_context_service.py:ValidationLog-backed context adapter` | Anti-corruption boundary for link and trace review runtime context. | Accepted-emission eligibility, governance link consumers, and integrity review trace have moved behind this boundary; direct link storage is preferred, but legacy fallback still reads bridge rows. | Delete or rewrite the adapter after direct runtime association storage covers legacy data, committed payload trace compatibility, and legacy review item id compatibility are replaced. | `backend/tests/test_review_runtime_context_service.py`, `backend/tests/test_runtime_authority_boundaries.py` |
| `backend/services/review_queue_service.py:ValidationLog bridge writer` | Fixture and compatibility writer for legacy review queue rows. | PCF submission and seed/import compatibility paths still create `ValidationLog` rows while bridge consumers are being retired. | Delete after fixture/import paths no longer create `ValidationLog` rows or after a dedicated legacy writer owns that compatibility shape. | `backend/tests/test_pcf_analysis_runtime.py`, `backend/tests/test_runtime_authority_boundaries.py`, `backend/tests/test_review_queue_service.py` |
| `backend/services/review_queue_projection_service.py:ValidationLog legacy flat adapter` | Projection-level legacy flat adapter for `ValidationLog` display payload and bridge status compatibility. | The canonical review queue route is bridge-free, but tests and explicit legacy compatibility still need the flat shape until legacy review-item id compatibility is retired. | Delete after legacy flat review-item compatibility no longer needs `ValidationLog.rfi_template_draft`, `ValidationLog.status`, or `ValidationLog.log_id` as adapter inputs. | `backend/tests/test_runtime_authority_boundaries.py`, `backend/tests/test_review_queue_projection_service.py` |
| `database.models.ValidationLog` | Legacy bridge model between submissions and analysis runtime queue items. | Holds submission-to-analysis references, compatibility payload/status, fixture shape, and v1 committed payload legacy trace ids during transition. | Delete or rename after `Submission` and analysis runtime objects have direct stable associations, X-resolution no longer depends on bridge payloads, review queue projection has a replacement observation source, and committed payload trace identity no longer depends on `validation_log_ids`. | `backend/tests/test_pcf_analysis_runtime.py`, `backend/tests/test_governance_analysis_events.py`, `backend/tests/test_runtime_authority_boundaries.py` |
| `SCHEMA_BOOTSTRAP_MODE=legacy` | Explicit opt-in for startup `create_all()` and `sync_schema()`. | Local or transitional deployments may still need legacy bootstrap while Alembic coverage is audited. | Delete after deployment scripts and CI run migrations out of process or default migrations startup consistently. | `backend/tests/test_schema_bootstrap_service.py` |

## Retired Candidates

| Candidate | Retired in | Reason | Protecting tests |
|---|---|---|---|
| `backend/database/triggers.sql` | PR10 | `backend/database/worm_triggers.py` is the installed trigger source, deployment-facing docs point to Python trigger bootstrap, and no startup path loads the SQL reference file. | `backend/tests/test_worm_trigger_service.py`, `backend/tests/test_runtime_authority_deletion_candidates_doc.py` |
| `backend/routes/analysis_runs.py:ANALYSIS_READ_SOURCE=artifact` | PR14 | `/api/analysis-runs` is DB-only and `/api/replay/analysis-runs` is the explicit artifact replay surface. | `backend/tests/test_analysis_artifact_service.py`, `backend/tests/test_runtime_authority_deletion_candidates_doc.py` |
| `database.models.AuditLog` | PR16 | `AuditTrail` is the canonical integrity commit record, verify/read authority is AuditTrail-only, the compatibility writer is retired, and `audit_logs` is dropped by a dedicated migration. | `backend/tests/test_governance_analysis_events.py`, `backend/tests/test_runtime_authority_boundaries.py`, `backend/tests/test_runtime_authority_deletion_candidates_doc.py` |
| `backend/services/x_resolution_service.py:ValidationLog bridge consumer` | PR26 | X-resolution task creation reads runtime review items directly, packet reads require stored `XResolutionTask.input_snapshot_json`, and `x_resolution_service.py` no longer calls the legacy flat projection adapter. | `backend/tests/test_x_resolution_routes.py`, `backend/tests/test_runtime_authority_boundaries.py`, `backend/tests/test_runtime_authority_deletion_candidates_doc.py` |
