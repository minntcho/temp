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

Status: compatibility writer retired; do not delete model/table yet.

- `database.models.AuditLog` remains until integrity verify/read paths and seed
  data use `AuditTrail` or DecisionReceipt-backed records only.
- AuditTrail-only verify/read authority is pinned by tests.
- `AuditLog` compatibility writer is retired; the model/table is not retired.

### Wave 3: Replay/artifact route split

Status: runtime fallback retired; do not delete yet.

- `backend/services/analysis_artifact_service.py`
- `/api/replay/analysis-runs` is the explicit artifact replay surface.
- `backend/routes/analysis_replay.py` owns the explicit artifact replay route.
- `/api/analysis-runs` is DB-only.
- `backend/routes/analysis_runs.py` no longer imports `AnalysisArtifactService`.
- `ANALYSIS_READ_SOURCE=artifact` runtime fallback is retired.

Delete `backend/services/analysis_artifact_service.py` only after replay,
import, and export ownership move to replacement artifact services.

### Wave 4: ValidationLog bridge retirement

Status: do not delete yet.

- `database.models.ValidationLog`
- `backend/services/review_queue_service.py:ValidationLog bridge projection`
- `backend/services/x_resolution_service.py:ValidationLog bridge consumer`

Delete only after review queue and X-resolution read direct runtime
associations.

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
| `backend/services/review_queue_service.py:ValidationLog bridge projection` | Labels bridge state and projects runtime review state for governance review queue. | Governance route still exposes bridge metadata for transition visibility. | Delete bridge projection after governance review queue reads direct runtime associations without `ValidationLog`. | `backend/tests/test_governance_analysis_events.py`, `backend/tests/test_runtime_authority_boundaries.py` |
| `backend/services/x_resolution_service.py:ValidationLog bridge consumer` | Legacy X-resolution packet reads raw candidate context from `ValidationLog.rfi_template_draft`. | X-resolution task creation has not been rewired to runtime queue snapshots. | Delete direct bridge call after X-resolution tasks use runtime queue item snapshots. | `backend/tests/test_runtime_authority_boundaries.py`, `backend/tests/test_x_resolution_routes.py` |
| `database.models.ValidationLog` | Legacy bridge model between submissions and analysis runtime queue items. | Holds submission-to-analysis references during transition. | Delete or rename after `Submission` and analysis runtime objects have direct stable associations and X-resolution no longer depends on bridge payloads. | `backend/tests/test_pcf_analysis_runtime.py`, `backend/tests/test_governance_analysis_events.py` |
| `database.models.AuditLog` | Legacy integrity compatibility model/table. | Existing deployments or fixtures may still contain rows while `AuditTrail` is canonical. | Delete after seed data, import paths, and compatibility references no longer need `AuditLog`, with a dedicated schema migration. | `backend/tests/test_governance_analysis_events.py`, `backend/tests/test_runtime_authority_deletion_candidates_doc.py` |
| `SCHEMA_BOOTSTRAP_MODE=legacy` | Explicit opt-in for startup `create_all()` and `sync_schema()`. | Local or transitional deployments may still need legacy bootstrap while Alembic coverage is audited. | Delete after deployment scripts and CI run migrations out of process or default migrations startup consistently. | `backend/tests/test_schema_bootstrap_service.py` |

## Retired Candidates

| Candidate | Retired in | Reason | Protecting tests |
|---|---|---|---|
| `backend/database/triggers.sql` | PR10 | `backend/database/worm_triggers.py` is the installed trigger source, deployment-facing docs point to Python trigger bootstrap, and no startup path loads the SQL reference file. | `backend/tests/test_worm_trigger_service.py`, `backend/tests/test_runtime_authority_deletion_candidates_doc.py` |
| `backend/routes/analysis_runs.py:ANALYSIS_READ_SOURCE=artifact` | PR14 | `/api/analysis-runs` is DB-only and `/api/replay/analysis-runs` is the explicit artifact replay surface. | `backend/tests/test_analysis_artifact_service.py`, `backend/tests/test_runtime_authority_deletion_candidates_doc.py` |
