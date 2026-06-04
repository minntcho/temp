# ValidationLog Bridge Retirement

Status: direct link storage and synthetic import started for Wave 4. This document does not authorize deletion.

`ValidationLog` is currently named like a log, but it still carries bridge
responsibilities between submitted PCF claims and DB-backed analysis runtime
objects. The retirement goal is to move each responsibility to its proper
runtime owner before deleting or renaming the bridge.

The first boundary is `ReviewRuntimeContextService`, documented in
`review-runtime-context.md`. It now prefers direct `SubmissionAnalysisQueueLink`
rows for submission-level lookup and keeps `ValidationLog` fallback for legacy
rows and legacy review item id compatibility.
Generated `review_context` artifacts can now import those direct rows after
seed and analysis artifacts are loaded, so synthetic anomaly fixtures no longer
need to rely on `ValidationLog` as the runtime association path.
The synthetic seed, anomaly, and injection contracts now label generated
`validation_logs.csv` rows as legacy bridge/projection fixtures rather than
review authority.

The second boundary is the review queue projection contract, documented in
`review-queue-projection-contract.md`. It defines how runtime status, display
payload, and legacy bridge compatibility should be separated before the
projection owner can stop depending on `ValidationLog`. The internal
implementation has started with `ReviewQueueProjectionService`, including a
direct `ReviewRuntimeLink` projection source backed by analysis runtime rows.
The canonical governance route now returns the bridge-free
`review_queue_read.v2` read view through `GET /api/governance/review-queue`.
Frontend Review Queue surfaces consume that read view through
`ReviewQueueViewItem`. The temporary `-v2` route suffix has been removed.

The committed payload trace identity plan is documented in
`../superpowers/plans/2026-06-03-review-trace-identity-contract.md`. Projection
work does not remove legacy validation ids from committed hashes. Current
`pcf_committed_payload.v2` moves runtime evidence into canonical trace and
isolates validation ids under `legacy_bridge`, but removing them from the
payload entirely requires a separate retirement path.

## Current Responsibilities

`ValidationLog` currently carries four distinct responsibilities:

1. Submission-to-analysis links:
   `sub_id`, `synthetic_bundle_id`, `analysis_run_id`, and `queue_item_id`.
2. Legacy review payload:
   `rfi_template_draft` stores the JSON review item used by older review queue
   and X-resolution paths.
3. Bridge status projection:
   `status` is exposed as `bridge_status`, but it must not override runtime
   review state projected from `AnalysisReviewEvent` and
   `AnalysisReviewQueueItem`.
4. Fixture/import shape:
   seed and synthetic import fixtures still know how to create `ValidationLog`
   rows.

These responsibilities must be split before `database.models.ValidationLog` can
be retired.

## Consumer Taxonomy

| Consumer | Category | Current dependency | Retirement blocker |
|---|---|---|---|
| `backend/services/review_queue_projection_service.py` | projection contract owner | Builds the internal v1 projection shape, separates `runtime_status` from `legacy_bridge`, can project direct `ReviewRuntimeLink` rows through analysis runtime data, and adapts back to the legacy flat response. | Canonical route consumers are cut over to the bridge-free read view; remaining blocker is deleting or replacing internal legacy flat adapter dependencies. |
| `backend/services/review_queue_service.py` | bridge writer | Creates `ValidationLog` rows for fixture and compatibility paths. The legacy flat facade is retired. | Delete the bridge writer after fixture/import paths no longer create `ValidationLog` rows. |
| `backend/services/x_resolution_service.py` | retired payload consumer | Material task creation reads runtime `review_items` directly, packet reads require `input_snapshot_json`, and `validation_log_id` is compatibility metadata only. | Keep `validation_log_id` nullable until task/list response compatibility is intentionally changed. |
| `backend/routes/governance.py` | route entrypoint link consumer | Treats `review_item_id` as a legacy id, then uses `ReviewRuntimeContextService` before calling runtime comparison reads; the legacy route's replacement header reuses the read-view canonical comparison URL helper. | Move the context service from legacy id lookup to direct runtime association storage while preserving route compatibility. |
| `backend/services/governance_service.py` | link-only consumer | Uses `ReviewRuntimeContextService` to find linked queue items for a submission, then reads runtime review state. | Move the context service from legacy bridge lookup to direct runtime association storage. |
| `backend/services/accepted_emission_eligibility_service.py` | link-only consumer | Uses `ReviewRuntimeContextService` to find queue items, then checks runtime resolution and applied results. | Keep it behind the context boundary while legacy fallback remains. |
| `backend/services/integrity_commit_service.py` | committed payload trace consumer | Uses `ReviewRuntimeContextService` for runtime links and legacy review item ids. v2 canonical trace records runtime links plus applied-result-to-review-event evidence, while legacy validation ids remain under `legacy_bridge`. | Keep legacy validation ids until committed payload hashes no longer include them and historical compatibility has an explicit retirement path. |
| `backend/services/synthetic_seed_importer.py` | fixture/import shape | Builds `ValidationLog` rows from seed CSV fields. | Fixture contracts need either direct runtime queue/link rows or an explicit legacy import adapter. |
| `backend/services/review_context_artifact_importer.py` | direct link import path | Imports generated `review_context` JSONL rows into `SubmissionAnalysisQueueLink` after seed and analysis artifacts are present. | Keep import order explicit and retain legacy seed fixtures until review queue projection no longer needs `ValidationLog` payload/status compatibility. |

## Legacy adapter allowed consumer registry

The remaining Review Queue legacy flat adapters are compatibility surfaces, not
runtime authority readers. Their allowed consumers are intentionally narrower
than the broader `ValidationLog` bridge taxonomy above.

Legacy flat `ReviewQueueService` facade is retired.

| Adapter | Allowed consumer | Delete trigger |
|---|---|---|
| `ReviewQueueProjectionService.from_validation_log()` | Internal implementation detail of `ReviewQueueProjectionService.legacy_flat_from_validation_log()`. No direct backend caller is allowed. | Delete with the projection-level legacy adapter. |
| `ReviewQueueProjectionService.legacy_flat_from_validation_log()` | Tests, fixture compatibility, and explicit legacy adapter verification only. No non-test backend caller is allowed. | Delete when legacy review-item id compatibility no longer needs a flat adapter. |

No live route, authority service, accepted-emission service, X Resolution service, or frontend component may call these adapters.

Delete this registry when the projection-level legacy adapter and legacy review-item id compatibility route are retired.

## ValidationLog direct model access registry

This registry is the only non-test backend model import allowlist for `ValidationLog`.
Adding another backend file that imports `ValidationLog` must update this table and the boundary test in the same PR.

| File | Allowed reason | Delete trigger |
|---|---|---|
| `backend/services/review_queue_projection_service.py` | Owns the projection-level legacy flat adapter. It may read `rfi_template_draft` as display payload and `status` only under `legacy_bridge`. | Delete after legacy flat review-item compatibility no longer needs a `ValidationLog` payload/status adapter. |
| `backend/services/review_queue_service.py` | Writes `ValidationLog` rows for current fixture and compatibility creation paths. The route-facing legacy flat facade is retired. | Delete after fixture/import paths no longer create `ValidationLog` rows. |
| `backend/services/review_runtime_context_service.py` | Anti-corruption boundary for direct-link lookup, legacy row fallback, and legacy review-item id compatibility. | Delete or rewrite after direct runtime association storage covers legacy data, committed trace compatibility, and legacy review-item id compatibility. |
| `backend/services/synthetic_seed_importer.py` | Imports legacy seed fixture rows that still contain `validation_logs` for bridge/display compatibility. | Delete after generated fixture contracts no longer create `ValidationLog` rows or after a dedicated legacy import adapter owns the shape. |
| `backend/services/x_resolution_service.py` | Reads optional legacy log metadata only to preserve `XResolutionTask.validation_log_id` and legacy timestamp compatibility during task creation. It must not read `rfi_template_draft` or `status` as packet authority. | Delete after `XResolutionTask.validation_log_id` response compatibility is intentionally retired. |

## Link-Only Consumers

Governance approval, accepted-emission eligibility, integrity commit payloads,
and the governance comparison route mainly need this association:

```text
Submission
-> ActivityData
-> AnalysisRun
-> AnalysisReviewQueueItem
-> AnalysisAppliedResult
```

They should not need the legacy review payload. A runtime association now exists
as:

```text
SubmissionAnalysisQueueLink
```

The dedicated link table was chosen because the association remains
PCF-submission specific.
`AnalysisReviewQueueItem` also serves imported and replayed analysis contexts, so
adding submission-only semantics there may blur its role.

Minimum association fields for a direct link are:

```text
sub_id
act_id
synthetic_bundle_id
analysis_run_id
initial_result_id
queue_item_id
field_path
source
```

This lets link-only consumers stop querying `ValidationLog` without
changing review decision authority.

## Payload Consumers

`x_resolution_service.py` no longer consumes legacy bridge payload. New material
task creation reads runtime `review_items` directly and uses `ValidationLog`
only to keep the optional legacy `validation_log_id`.

New material tasks store their own stable packet input fields:

```text
XResolutionTask.input_snapshot_schema_version
XResolutionTask.input_snapshot_json
XResolutionTask.input_snapshot_hash_sha256
```

Packet reads require the stored snapshot. Older unsnapshotted tasks return an
explicit packet snapshot error instead of reconstructing input from
`ValidationLog.rfi_template_draft`.

## Bridge Status

`ValidationLog.status` is compatibility state only.

Allowed use:

```text
ValidationLog.status
-> ReviewQueueProjectionService.legacy_flat_from_validation_log()
-> bridge_status / queue_status compatibility fields
```

Runtime overlay use:

```text
ReviewRuntimeContextService.get_legacy_review_item_context()
-> ReviewRuntimeLink
-> ReviewQueueService._runtime_review_projection()
-> review_status / resolution_status compatibility fields
```

Disallowed use:

```text
ValidationLog.status
-> canonical review_status
-> canonical resolution_status
-> accepted-emission eligibility
-> rollup eligibility
```

Runtime review state must come from `AnalysisReviewEvent` projection or explicit
runtime queue state.

## Review Queue Legacy Bridge Coupling Retirement Trigger

Frontend legacy review ids may be read only by mock draft compatibility code.
Live Review Queue panels must use `ReviewQueueViewItem.item_key` and
`runtime_ref` for routing, status, and authority; `compat.legacy_review_item_id`
is not a runtime key.

The legacy Review Queue flat response can be retired after all of these are
true:

1. Frontend Review Queue components consume `ReviewQueueViewItem`, not legacy
   `ReviewQueueItem` bridge fields.
2. Frontend comparison flow uses
   `GET /api/analysis-runs/{analysis_run_id}/review-queue/{queue_item_id}/comparison`.
3. `GET /api/governance/review-queue-v2` has been promoted back to canonical
   `GET /api/governance/review-queue`. Done.
4. No non-adapter frontend code reads `review_item_id`, `queue_status`,
   `bridge_status`, or `bridge_status_source`.
5. Tests prove `ValidationLog.status` cannot drive canonical review status,
   accepted-emission eligibility, or rollup eligibility.

## Retirement Sequence

Wave 4 should split into small implementation PRs:

1. Introduce `ReviewRuntimeContextService` as the boundary and move one
   link-only consumer behind it.
2. Move remaining link-only consumers to the context boundary.
3. Add direct submission-to-analysis queue association behind the boundary. Done
   with `SubmissionAnalysisQueueLink`.
4. Make the context service prefer direct links while keeping legacy fallback.
   Done for submission-level lookup and synthetic `review_context` imports.
5. Route integrity committed payload trace through the context boundary. Done.
   v2 canonical trace uses runtime evidence and preserves validation ids only
   under `legacy_bridge`.
6. Add an X-resolution packet input snapshot or runtime packet source. Done for
   material task packet reads with `XResolutionTask.input_snapshot_json`.
7. Move X-resolution task creation off the legacy flat projection adapter. Done
   for PCF runtime material tasks.
8. Remove the X-resolution packet fallback to the legacy flat projection
   adapter. Done.
9. Retire the governance review queue bridge projection or keep a compatibility
   adapter that no longer depends on `ValidationLog`. Started for runtime status
   overlay, internal `ReviewQueueProjectionService`, and direct runtime-link
   projection. Done for the route-facing review queue response:
   `/api/governance/review-queue` now returns the bridge-free read view, and
   the legacy flat adapter is no longer the canonical route contract. The
   `ReviewQueueService` legacy flat facade is retired; the projection-level
   adapter remains fixture/compatibility-only.
10. Define committed payload trace identity replacement before removing
   `review_trace.validation_log_ids`.
11. Retire fixture/import paths that still create `ValidationLog`.
12. Delete or rename `database.models.ValidationLog` only after the registry
   conditions and protecting tests are green.

## Non-Goals For The Next PR

- Do not delete or rename `ValidationLog`.
- Do not remove `XResolutionTask.validation_log_id`.
- Do not change accepted-emission eligibility behavior.
- Do not change schema bootstrap or trigger bootstrap.
- Do not delete `AnalysisArtifactService`.
