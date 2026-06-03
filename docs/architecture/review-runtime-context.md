# Review Runtime Context

Status: boundary with direct link storage.

`ReviewRuntimeContext` is the anti-corruption boundary for review context that
currently leaks through `ValidationLog`.

It is not a new decision engine and it is not a replacement policy catalog. Its
job is to provide context that lets other services find runtime review objects
without learning the storage shape of the legacy bridge.

## Why This Exists

`ValidationLog` became an accidental context carrier. Different domains use it
for different reasons:

- link-only consumers need submission/activity to analysis queue item keys;
- payload consumers need review item packet context;
- projection consumers need compatibility fields for existing review queue
  responses;
- fixture/import paths still seed the older bridge shape.

Those are cross-cutting concerns, but they should not become one larger shared
model. The boundary separates the context contract from the storage used to
serve it.

## Boundary Responsibilities

`ReviewRuntimeContextService` may provide:

1. Link context:
   submission/activity to `AnalysisRun` and `AnalysisReviewQueueItem` keys.
2. Legacy id context:
   compatibility ids such as `legacy_validation_log_id` while old routes still
   accept them.
3. Future snapshot context:
   payload snapshots only after an explicit X-resolution or review snapshot
   storage decision.

`ReviewRuntimeContextService` must not:

- decide review status;
- decide accepted-emission eligibility;
- decide X-resolution policy;
- create governance approval;
- treat `ValidationLog.status` as canonical runtime state;
- parse `rfi_template_draft` for link-only consumers.

Runtime review state remains owned by `AnalysisReviewEvent` projection and
explicit runtime queue state.

## Current Implementation

The current implementation uses direct links first and keeps a legacy fallback:

```text
ReviewRuntimeContextService
-> SubmissionAnalysisQueueLink
-> fallback: ValidationLog-backed link lookup
-> ReviewRuntimeLink[]
```

`SubmissionAnalysisQueueLink` is an internal storage detail of this boundary.
Consumers should not query it directly.

Current boundary consumers:

```text
AcceptedEmissionEligibilityService
-> ReviewRuntimeContextService.list_links_for_submission()

GovernanceService
-> ReviewRuntimeContextService.list_links_for_submission()

Governance review comparison route
-> ReviewRuntimeContextService.get_legacy_review_item_context()

Governance review queue projection
-> ReviewQueueService
-> ReviewQueueProjectionService
-> ReviewRuntimeContextService.get_legacy_review_item_context()

IntegrityCommitService
-> ReviewRuntimeContextService.list_links_for_submission()
-> ReviewRuntimeContextService.list_legacy_review_item_ids_for_submission()
```

Accepted-emission eligibility and governance approval/rejection are link-only.
They need runtime queue item keys so they can verify or update runtime review
state. They do not need legacy review payload.

Integrity commit payloads are trace consumers. They use runtime links for
analysis run, queue item, and applied result trace fields, while keeping the
existing `validation_log_ids` payload field through legacy id context.

The governance comparison route still accepts the legacy `review_item_id`, so
the context service preserves `legacy_validation_log_id` compatibility while
resolving the runtime queue item key behind the boundary.

The governance review queue still owns the compatibility response shape through
`ReviewQueueService`, including legacy payload and bridge status fields.
`ReviewQueueProjectionService` now builds the internal v1 projection shape, and
its runtime review status overlay resolves through `ReviewRuntimeContextService`
instead of treating `ValidationLog` queue keys as the direct runtime context.
The target response contract for splitting runtime status, display payload, and
legacy bridge fields is documented in `review-queue-projection-contract.md`.

## ReviewRuntimeLink

The v0 link shape is:

```text
sub_id
synthetic_bundle_id
analysis_run_id
queue_item_id
initial_result_id?
activity_id?
field_path?
legacy_validation_log_id?
source
```

`legacy_validation_log_id` remains part of the boundary because current
governance routes and committed payloads still use legacy review item ids. It is
compatibility context, not a new authority. Direct links may be enriched with a
matching legacy id when the bridge row still exists.

## Migration Order

1. Move link-only consumers behind `ReviewRuntimeContextService`.
2. Add direct link storage only after the boundary is stable. Done with
   `SubmissionAnalysisQueueLink`.
3. Make the service prefer direct links and keep `ValidationLog` fallback. Done
   for submission-level link lookup.
4. Route integrity review trace through the context boundary while preserving
   the committed payload shape. Done.
5. Move payload consumers to task or review item snapshots.
6. Retire bridge projection once route/UI compatibility no longer depends on
   `ValidationLog`. Started for the governance review queue runtime status
   overlay; legacy payload and bridge status fields remain compatibility
   projection. The next boundary is the review queue projection contract.
7. Delete or rename `ValidationLog` only after the deletion registry conditions
   are satisfied.

## Non-Goals

- Do not delete or rename `ValidationLog`.
- Do not change governance review queue response shape.
- Do not create an ActionGate or policy catalog here.
