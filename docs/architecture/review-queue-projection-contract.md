# Review Queue Projection Contract

Status: internal projection service, runtime-link projection source, and transitional v2 read view started for Wave 4.

This document defines the backend contract for the governance review queue
projection. It does not change the current `/api/governance/review-queue`
response shape by itself.

The goal is to separate these concerns before retiring `ValidationLog`:

- runtime review authority;
- review context lookup;
- display payload assembly;
- legacy bridge compatibility.

## Why This Exists

`ReviewQueueService.from_validation_log()` currently combines several jobs in
one flat dictionary:

- reads display payload from `ValidationLog.rfi_template_draft`;
- exposes `ValidationLog.log_id` as `review_item_id`;
- exposes `ValidationLog.status` as `queue_status` and `bridge_status`;
- overlays runtime `review_status` and `resolution_status`;
- labels the runtime overlay source.

That shape works during the bridge period, but it makes storage look like API
contract. The next step is to define a projection contract that makes runtime
authority and legacy compatibility explicit.

This is not an ActionGate policy, AuthZ policy, or publish policy. It is a
projection contract: it defines how multiple sources are assembled for API and
UI consumption.

## Contract Shape

The v1 projection should use named sections instead of a single mixed flat
object:

```json
{
  "identity": {
    "review_item_id": "legacy:123",
    "source": "legacy_validation_log"
  },
  "runtime_ref": {
    "synthetic_bundle_id": "pcf_runtime",
    "analysis_run_id": "AR-0001",
    "queue_item_id": "RQ-0001",
    "initial_result_id": "IAR-0001"
  },
  "target": {
    "sub_id": 10,
    "activity_id": 55,
    "field_path": "activity_data.raw_input",
    "field_label": "Material"
  },
  "observation": {
    "raw_value": "mystery laminate",
    "normalized_value": "UNKNOWN",
    "engine": "sklearn",
    "decision": "evidence_required",
    "confidence": 0.12,
    "candidate_json": []
  },
  "runtime_status": {
    "review_status": "NEEDS_EVIDENCE",
    "resolution_status": "RFI_PENDING",
    "source": "analysis_review_event_projection"
  },
  "legacy_bridge": {
    "legacy_validation_log_id": 123,
    "bridge_status": "OPEN",
    "queue_status": "OPEN",
    "source": "validation_log",
    "deprecated": true
  },
  "projection_meta": {
    "schema_version": "review_queue_projection.v1",
    "payload_source": "validation_log_rfi_template_draft"
  }
}
```

The current route keeps returning its legacy flat response while
`ReviewQueueProjectionService` produces this shape internally and adapts it back
through a legacy flat response adapter. The service can also build this shape
from a direct `ReviewRuntimeLink` and analysis runtime rows without reading
`ValidationLog`; route cutover is still a later step.

## External Review Queue Read View v2

`GET /api/governance/review-queue-v2` is a transitional endpoint for retiring
Review Queue legacy bridge coupling. It is not the final canonical URL. After
frontend consumers switch to the bridge-free shape and the legacy flat response
is removed, the canonical target is `/api/governance/review-queue`.

The response schema is `review_queue_read.v2`. It may be assembled from the
internal projection contract, but route output must not expose `legacy_bridge`,
`bridge_status`, `bridge_status_source`, `queue_status`, or legacy
`review_item_id` as primary frontend fields.

The v2 route is still a read view. It must not create review decisions, applied
results, audit records, accepted emissions, integrity commits, or decision
receipts. Runtime status remains projected from runtime review authority rather
than `ValidationLog.status`.

## Source Rules

| Section | Current source | Target source | Rule |
|---|---|---|---|
| `identity` | `ValidationLog.log_id` | Stable review projection id or runtime queue id alias | Keep legacy id explicit while routes still accept it. |
| `runtime_ref` | `ReviewRuntimeContextService` plus `ValidationLog` fallback | `ReviewRuntimeContextService` direct links | Runtime references must be resolved through the context boundary. |
| `target` | Legacy review payload plus context link fields | `SubmissionAnalysisQueueLink`, `ActivityData`, and runtime target metadata | Prefer direct context and runtime rows; use legacy payload only for missing display labels. |
| `observation` | `ValidationLog.rfi_template_draft` or runtime `InitialAnalysisResult` for direct-link projections | Projection snapshot or runtime initial result plus resolver output | Treat legacy payload as a display source, not authority. |
| `runtime_status` | `AnalysisDbReadService` over `AnalysisReviewEvent` projection | Same | Never read runtime review status from `ValidationLog.status`. |
| `legacy_bridge` | `ValidationLog` | Compatibility adapter only | Mark as deprecated and keep separate from runtime status. |
| `projection_meta` | Not explicit | Projection service | Record schema and payload source for debugging and retirement. |

## Flat Response Mapping

The current flat fields should map into v1 sections like this:

| Current field | v1 section | Authority note |
|---|---|---|
| `review_item_id` | `identity.review_item_id` | Legacy id until a stable projection id exists. |
| `sub_id` | `target.sub_id` | Claim context, not review authority. |
| `synthetic_bundle_id` | `runtime_ref.synthetic_bundle_id` | Runtime reference. |
| `analysis_run_id` | `runtime_ref.analysis_run_id` | Runtime reference. |
| `queue_item_id` | `runtime_ref.queue_item_id` | Runtime reference. |
| `field_path`, `field_label` | `target` | Display target metadata. |
| `raw_value`, `normalized_value`, `engine`, `decision`, `confidence`, `candidate_json`, `ai_status`, `admin_action`, `rfi_template_draft` | `observation` | Display payload. Some fields still depend on legacy payload. |
| `review_status`, `resolution_status`, `runtime_status_source` | `runtime_status` | Canonical runtime status projection. |
| `queue_status`, `bridge_status`, `bridge_status_source` | `legacy_bridge` | Deprecated compatibility fields. |
| `created_at` | `projection_meta` or section-specific timestamp | Source timestamp, not a decision timestamp. |

## Projection Rules

1. Runtime status must come from `AnalysisReviewEvent` projection or explicit
   runtime queue state.
2. `ValidationLog.status` may appear only under `legacy_bridge`.
3. Display payload may read `ValidationLog.rfi_template_draft` for legacy flat
   projections. Direct-link projections may use runtime `InitialAnalysisResult`
   as `analysis_runtime_initial_result` while route compatibility remains on
   the legacy flat response.
4. `ReviewRuntimeContextService` owns runtime reference lookup.
5. The projection layer must not create review decisions, applied results,
   accepted emissions, audit records, or decision receipts.
6. The projection layer must label legacy sources instead of hiding them.

## Trace Identity Boundary

This contract does not define committed integrity payload trace ids.

`AuditTrail` currently writes `pcf_committed_payload.v2` for new approvals while
historical v1 payloads remain supported. The review queue projection contract can
decide how review items are assembled for API/UI consumption, but it cannot
decide which ids are safe to commit into integrity hashes.

The trace identity plan lives in
`../superpowers/plans/2026-06-03-review-trace-identity-contract.md`.

`ValidationLog` cannot be deleted only because projection work is complete.
Committed payload v2 moves runtime evidence into canonical trace and isolates
legacy validation ids under `legacy_bridge`, but those ids still remain hashed
compatibility evidence until a separate retirement path removes them. The
runtime evidence anchor includes `AnalysisAppliedResult.review_event_id`.

## Observation Source Boundary

This contract names the `observation` section, but it does not choose the final
replacement source for observation payloads.

Current legacy flat display payloads may still read
`ValidationLog.rfi_template_draft`. Runtime-link projections can use
`InitialAnalysisResult` and `AnalysisReviewQueueItem` as a non-legacy
observation source, but future work must still decide whether route-facing
payloads need a projection snapshot, resolver output, or another explicit
observation source before the legacy review payload responsibility can retire.

## Implementation Sequence

1. Define this contract. Done by this document.
2. Add `ReviewQueueProjectionService` that builds a v1 projection internally
   while preserving the current route response through a legacy flat adapter.
   Done.
3. Move `ReviewQueueService.from_validation_log()` transformation logic into
   the projection service. Done.
4. Add tests that runtime status is read from the v1 `runtime_status` section
   and legacy bridge state is isolated under `legacy_bridge`. Started.
5. Add runtime-link projection assembly from `ReviewRuntimeLink` plus
   `AnalysisDbReadService`, without reading `ValidationLog`. Done.
6. Add a route or opt-in response version only after consumers are ready.
   Done with the transitional `/api/governance/review-queue-v2` read view;
   frontend Review Queue consumers now fetch `/api/governance/review-queue-v2`
   through a v2 read-view adapter.
7. Replace legacy display payload source with projection snapshot or runtime
   observation source for route-facing consumers. Started for the v2 frontend
   path; the canonical legacy route and compatibility adapter still remain.
8. Retire `ReviewQueueService.from_validation_log()`.
9. Revisit `ValidationLog` deletion only after fixture/import, legacy id
   compatibility, committed payload trace ids, and observation source
   replacement are retired or explicitly replaced.

## Non-Goals

- Do not change `/api/governance/review-queue` response shape in the contract
  PR.
- Do not treat frontend component fields as the source of truth for this
  contract.
- Do not delete or rename `ValidationLog`.
- Do not remove legacy review item ids yet.
- Do not introduce ActionGate, AuthZ policy catalog, or decision policy logic.
- Do not make projection output a new authority record.
- Do not define or migrate `integrity_commit_service` committed payload trace
  ids here.
- Do not choose the final replacement source for `observation` payloads here.
