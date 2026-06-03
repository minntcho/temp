# Review Trace Identity Contract Plan

Status: planning document for the next runtime authority trace step.

This plan follows `docs/architecture/review-queue-projection-contract.md`. That projection contract separates display/API assembly from runtime authority. This document covers the different problem that the projection contract intentionally does not solve: which review trace identities belong in committed integrity payloads.

## Why This Exists

`ValidationLog` used to carry several unrelated responsibilities:

- display payload for the governance review queue;
- legacy review item ids;
- submission-to-analysis queue links;
- review trace ids that appear in committed integrity payloads.

Recent Wave 4 work moved link-only consumers behind `ReviewRuntimeContextService`, introduced direct link storage, and removed X-resolution packet reads from `ValidationLog` bridge payloads. PR147 defined the review queue projection contract, but it deliberately remains a projection/display contract.

The remaining trace problem is different: `AuditTrail` committed payloads still include legacy `validation_log_ids` as part of `review_trace`. A display projection contract cannot decide what ids are safe to commit into integrity hashes.

## Current Facts To Pin

1. `AuditTrail.snapshot_json` exists and stores the committed payload body.
2. Current `GovernanceService.verify_integrity()` does not verify by re-hashing `AuditTrail.snapshot_json`.
3. Current verification rebuilds the payload from live DB state via `build_committed_payload(db, submission_id)` and compares the computed hash to `AuditTrail.payload_hash_sha256`. It reads the stored payload `schema_version` before selecting the live-state payload builder.
4. Historical `pcf_committed_payload.v1` includes `review_trace.validation_log_ids` as a legacy bridge trace field. Current `pcf_committed_payload.v2` moves legacy validation ids under `review_trace.legacy_bridge`.
5. `ValidationLog` is not the formal review authority. Formal review authority lives in runtime review records such as `AnalysisReviewEvent` and `AnalysisAppliedResult`.
6. `AnalysisAppliedResult.review_event_id` exists for new explicit runtime
   linkage. `resolve_review_item()` stores the review event id on the applied
   result it creates, and `append_applied_result()` links to the latest
   resolved review event only when that origin is explicit and deterministic.

These facts mean committed payload shape changes are not harmless refactors. Because verification recomputes from live state, changing `build_committed_payload()` can affect verification of already committed `AuditTrail` rows.

## Policy Split

Use three separate policy/contract categories:

```text
Decision policy
= may this action happen?
Examples: accepted-emission eligibility, rollup publish readiness.

Trace identity policy
= which review/runtime ids and stable contents prove that the decision was supported?
Examples: runtime links, applied result contents, applied-result-to-review-event linkage.

Projection policy
= how should API/UI consumers see a review item?
Examples: observation, runtime_status, legacy_bridge.
```

PR147 covers projection policy. This document covers trace identity policy.

## Verification Modes

The word `verify` must be split into two questions:

```text
Stored snapshot integrity
= Does AuditTrail.snapshot_json still hash to AuditTrail.payload_hash_sha256?

Live state integrity
= Does the current DB state rebuild to the same committed payload hash?
```

Current public `GovernanceService.verify_integrity()` preserves the legacy live-state
compatibility behavior: it rebuilds the committed payload from current DB state
and compares that hash to `AuditTrail.payload_hash_sha256`.

`backend/services/integrity_commit_service.py` also exposes
`verify_stored_snapshot_integrity()` for the separate question: whether the
stored `AuditTrail.snapshot_json` still hashes to the stored hash.

Version-aware verification surfaces support both questions and read the stored
payload `schema_version` before selecting a payload builder.

## Current Trace Shape

`pcf_committed_payload.v2` splits review trace into three sections:

```json
{
  "review_trace": {
    "canonical": {
      "runtime_links": [
        {
          "synthetic_bundle_id": "pcf_runtime",
          "analysis_run_id": "AR-0001",
          "queue_item_id": "RQ-0001",
          "initial_result_id": "IAR-0001"
        }
      ],
      "applied_results": [
        {
          "applied_id": "APP-0001",
          "review_event_id": "REV-0001",
          "initial_result_id": "IAR-0001",
          "applied_value": "12300",
          "applied_unit": "kWh",
          "applied_policy": "ACCEPT_INITIAL"
        }
      ]
    },
    "record": {
      "review_events": [
        {
          "review_event_id": "REV-0001",
          "action": "APPROVE_SUBMISSION",
          "review_status": "HUMAN_CONFIRMED",
          "resolution_status": "RESOLVED"
        }
      ]
    },
    "legacy_bridge": {
      "validation_log_ids": [1, 2],
      "deprecated": true
    }
  }
}
```

## Canonical vs Record vs Legacy Bridge

Canonical trace contains facts that must be protected by the integrity hash:

- runtime link identity;
- final applied result stable content;
- the explicit linkage from each applied result to the review event that authorized it.

Record trace may contain richer provenance:

- review event action;
- statuses;
- reason codes;
- reviewer/comment metadata when needed by future audit surfaces.

Legacy bridge trace contains compatibility ids only:

- `validation_log_ids`;
- legacy review item ids;
- deprecated bridge references.

`validation_log_ids` must not remain the top-level official trace identity in future committed payload versions.

## Explicit Applied Result Linkage

A v2 canonical trace requires explicit applied-result-to-review-event linkage.

Preferred schema direction:

```text
AnalysisAppliedResult.review_event_id
```

Rationale:

- the applied result should own its own review-event origin;
- a separate link table would recreate a bridge pattern similar to the one being retired;
- canonical integrity should not rely on loose matching by queue item and timestamp.

`resolve_review_item()` populates `review_event_id` when it creates both the review event and applied result in the same command.

`append_applied_result()` must not create an applied result without a resolved review event origin. It links to the latest resolved review event only if that relation is explicit and deterministic.

## Historical Backfill Stance

Do not infer historical `review_event_id` linkage from `queue_item_id`, timestamps, or ordering.

Historical rows without explicit `review_event_id` must remain in a legacy trace mode. The system may record that linkage is unavailable for v1-era data, but it must not pretend a guessed link is an integrity fact.

Reason:

- inferred links can be wrong;
- once written, an inferred link looks like verified history;
- integrity systems should distinguish unknown from known.

Preferred stance:

```text
v1-era applied results: no canonical review_event_id linkage guarantee.
v2-era applied results: review_event_id linkage required.
```

## Implementation Sequence

### PR148: Review Trace Identity Contract

- Add or link this planning document from the runtime authority docs.
- State that PR147's projection contract does not define committed payload trace ids.
- Pin the current verification mode as live-state recomputation.
- Pin `validation_log_ids` as a legacy bridge trace in `pcf_committed_payload.v1`.
- Require explicit `review_event_id` linkage before any v2 canonical trace.
- State that historical linkage must not be inferred.

### PR149: ReviewQueueProjectionService, parallel track

Projection work can proceed independently from trace identity work.

- Add a projection service that builds the v1 projection shape internally.
- Keep current route response shape while using a legacy flat adapter.
- Do not change committed payload trace.

### PR150: Version-Aware AuditTrail Verification

- Split stored snapshot integrity from live state integrity.
- Use stored payload schema version to choose verification strategy.
- Keep `pcf_committed_payload.v1` verification compatible.
- Prepare for `pcf_committed_payload.v2` without breaking existing audit trails.
- Keep the existing `GovernanceService.verify_integrity()` response shape on the
  live-state compatibility path.

### PR151: Explicit Review Event Linkage

- Add `AnalysisAppliedResult.review_event_id`.
- Populate it for new applied results created by `resolve_review_item()`.
- Define deterministic rules for `append_applied_result()`.
- Do not infer historical links.
- Keep `pcf_committed_payload.v1` unchanged; the new linkage is a prerequisite
  for v2 canonical trace, not v2 itself.

### PR152: `pcf_committed_payload.v2`

- Introduce v2 review trace shape.
- Move `validation_log_ids` under `legacy_bridge`.
- Put applied result stable content plus `review_event_id` linkage in canonical trace.
- Keep rich review event details under `record`.
- Keep historical `pcf_committed_payload.v1` verification compatible through
  stored-schema dispatch.

## Non-Goals

- Do not change `AuditTrail` payload shape in this planning PR.
- Do not add ActionGate, AuthZ catalog, or policy bundle logic here.
- Do not delete or rename `ValidationLog`.
- Do not change `/api/governance/review-queue` response shape.
- Do not infer historical review-event linkage.
- Do not add `AnalysisAppliedResult.review_event_id` in this planning PR.
- Do not change accepted-emission eligibility behavior.

## Success Criteria

This planning step is complete when the repo has a documented boundary saying:

- projection contracts do not solve integrity trace identity;
- current verification is live DB recomputation;
- v1 committed payload trace still contains legacy bridge ids;
- v2 requires explicit applied-result-to-review-event linkage;
- historical missing links remain explicitly legacy rather than guessed.
