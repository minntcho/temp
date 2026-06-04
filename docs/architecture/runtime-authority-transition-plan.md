# Runtime Authority Transition Plan

Status: draft for architecture discussion

This document is a migration guide for the current mixed backend/frontend/artifact state. It does not replace the architecture spine in `README.md`, `multi-tier-workflow-architecture.md`, or `analysis-run-pipeline.md`.

The goal is narrower:

```text
Keep the current MVP working, but prevent new live governance authority from growing in the wrong place.
```

## Why This Exists

The repository is in a transition state. It has three useful but different kinds of code:

1. live DB-backed runtime code,
2. replay/demo/artifact code,
3. legacy bridge code that connects older governance paths to newer analysis runtime paths.

The problem is not that these all exist. The problem is when one kind of code silently starts acting like another kind of code.

Examples:

- artifact review events acting like live review decisions,
- `ValidationLog.status` acting like canonical review state,
- `pcf.py` creating new review authority directly,
- rollup treating a submitted or accepted claim as the final reviewed emission value.

This plan treats "planes" as risk labels, not as strict package boundaries. The immediate objective is not to split the repository into three new subsystems. The immediate objective is to protect authority-changing writes.

## Authority Vocabulary

This document uses "authority" narrowly.

- Authority means the component or record that is allowed to create or preserve a policy-relevant fact.
- Projection means a derived view of authority, useful for UI or compatibility, but not the decision trace itself.
- Bridge means transitional state that links older objects to newer runtime objects.
- Artifact means replayable or importable evidence/output. It may be trustworthy evidence, but it is not live runtime authority by default.
- Scenario prototype means demo or generated state used to validate UX and workflow ideas. It must not be treated as production authority.

A record can be live runtime data without being final authority.

For example:

- `Submission` is authority for the supplier claim.
- `InitialAnalysisResult` is authority for the first automatic observation.
- `AnalysisReviewEvent` is authority for the human/policy decision trace.
- `AnalysisAppliedResult` is authority for the reviewed value of a queue item.
- Future `AcceptedEmission` would be authority for rollup eligibility.

## Current Transitional Architecture

Current `main` should be read as three coexisting areas.

```text
Runtime Authority Plane
  live application state and review decisions

Replay / Artifact Plane
  generated scenarios, offline evaluation, replay, import/export, demo fixtures

Legacy Bridge Plane
  compatibility rows that connect older governance behavior to newer runtime objects
```

These labels answer this question:

```text
If this code writes something, is it creating live operational authority,
creating replay/demo evidence, or connecting two generations of code?
```

They should not be used as a reason to introduce broad abstractions, large renames, or package rewrites.

## Plane Definitions

### Runtime Authority Plane

This is where live operational state, review decisions, and reviewed runtime values are created or preserved.

Runtime Authority Plane does not mean every runtime row is final business truth. It means live authority-changing writes must be controlled here. Different records own different kinds of authority.

Current examples:

- `backend/services/analysis_runtime_service.py`
- `backend/services/analysis_db_service.py`
- `backend/services/analysis_review_command_service.py`
- DB models for `AnalysisRun`, `InitialAnalysisResult`, `AnalysisReviewQueueItem`, `AnalysisReviewEvent`, `AnalysisAppliedResult`
- DB model for `XResolutionTask`

Important distinctions:

- `Submission` and `ActivityData` are live runtime rows, but they are claim authority, not final emission authority.
- `InitialAnalysisResult` is automatic observation authority. A human review must not overwrite it.
- `AnalysisReviewEvent` is the review decision trace.
- `AnalysisAppliedResult` is the reviewed runtime value for an analysis queue item.
- `AnalysisAppliedResult` is queue-item scoped. It does not mean the whole submission, product, period, or campaign is accepted for rollup.
- `AnalysisAppliedResult` is not the same thing as future `AcceptedEmission`.

Core rule:

```text
New live review decisions should go through AnalysisReviewCommandService or an explicit wrapper that calls it without bypassing transition validation.
```

### Replay / Artifact Plane

This is where generated, replayable, imported, exported, and demo data belongs.

Current examples:

- `backend/services/analysis_artifact_service.py`
- `backend/services/anomaly_artifact_service.py`
- synthetic generator outputs
- JSON/JSONL/CSV artifact bundles
- frontend injection workflow and demo fallback rows

Allowed roles:

- scenario generation,
- offline evaluation,
- replay,
- fixture production,
- import source,
- export or audit bundle,
- UI demo fallback.

Disallowed roles:

- live review decision authority,
- live queue current-state authority,
- live applied result authority,
- implicit production approval.

Core rule:

```text
Artifacts can become runtime state only through an explicit importer or command path.
```

### Legacy Bridge Plane

This is where transitional compatibility objects live.

Current example:

- `ValidationLog`

`ValidationLog` currently does more than a plain log. It can carry:

- `sub_id`,
- `synthetic_bundle_id`,
- `analysis_run_id`,
- `queue_item_id`,
- legacy review payload/status fields.

That makes it a bridge between older submission/governance flow and newer DB-backed analysis runtime flow.

Allowed roles:

- connect a `Submission` to analysis runtime identifiers,
- preserve older dashboard/review behavior during migration,
- provide compatibility projection for existing UI and service code.

Disallowed roles:

- canonical review decision trace,
- canonical current review state,
- final applied result,
- rollup-eligible emission authority.

Core rule:

```text
ValidationLog may connect objects, but AnalysisReviewEvent owns review decisions.
ValidationLog.status must not override review state projected from runtime review events.
```

Current bridge projection owner:

| Surface | Reason | Delete condition |
|---|---|---|
| `backend/services/review_queue_projection_service.py` / `backend/services/review_queue_service.py` | `ReviewQueueProjectionService` owns the internal projection contract shape; `ReviewQueueService` remains the bridge writer and legacy flat route adapter. | Delete the bridge adapter when governance review queue no longer needs `ValidationLog` for compatibility payload or bridge status fields. |

Current allowed external direct bridge projection consumer:

None. X-resolution task creation reads runtime review items directly, and packet
reads require stored `XResolutionTask.input_snapshot_json`.

New runtime authority consumers must not call `ReviewQueueService.legacy_flat_from_validation_log()` directly.

Current link-only context boundary:

| Surface | Reason | Delete condition |
|---|---|---|
| `backend/services/review_runtime_context_service.py` | Provides `ReviewRuntimeLink` context for consumers that need submission-to-analysis queue links or legacy review item id compatibility without legacy payload. It prefers `SubmissionAnalysisQueueLink` and keeps `ValidationLog` fallback. | Remove legacy fallback after direct link storage covers legacy data and legacy review item id compatibility is replaced. |

Current committed payload trace identity boundary:

| Surface | Reason | Delete condition |
|---|---|---|
| `docs/superpowers/plans/2026-06-03-review-trace-identity-contract.md` / `AnalysisAppliedResult.review_event_id` | Separates committed integrity trace ids from review queue projection shape. Historical `pcf_committed_payload.v1` carries top-level `review_trace.validation_log_ids`; current `pcf_committed_payload.v2` puts runtime links and applied-result-to-review-event linkage under canonical trace, with legacy validation ids isolated under `legacy_bridge`. | Keep v1 verification compatible through stored-schema dispatch. Remove legacy validation ids only after committed payload hashes no longer include them and historical compatibility has an explicit retirement path; do not infer historical links. |

Runtime commit hashes are execution-bound. Random runtime IDs are part of the
committed v2 trace, so live re-execution of the same input is not expected to
produce the same hash. Synthetic and replay artifacts may keep deterministic IDs
as a separate fixture contract.

## Current Code Mapping

| Surface | Current role | Target direction | Near-term treatment |
|---|---|---|---|
| `backend/routes/pcf.py` | HTTP intake and response wrapper for PCF submission commands | Thin intake orchestration | Do not add new review authority here. Keep write behavior behind the command service. |
| `backend/services/pcf_submission_command_service.py` | PCF submission persistence, activity persistence, analysis runtime creation, validation bridge creation, and X Resolution task creation | PCF submission command boundary | Preserve current behavior while splitting later hardcoded input and bridge responsibilities into narrower services. |
| `Submission` / `ActivityData` | Live supplier claim and submitted activity rows; currently also carry calculated totals and workflow status | Claim authority, not final emission authority | Do not add new final-emission semantics here. Keep legacy fields working until `AcceptedEmission` exists. |
| `backend/services/analysis_runtime_service.py` | Creates DB-backed `AnalysisRun`, `InitialAnalysisResult`, and `AnalysisReviewQueueItem` for PCF submissions | Runtime analysis application boundary | Keep growing as runtime creation boundary, but address ID generation later. |
| `backend/services/analysis_review_command_service.py` | Appends DB review events, applied results, links new applied results to their review-event origin, and validates review transitions | Only live review command boundary | New live review decisions should route through this service. New applied results must not be created without an explicit resolved review event origin. |
| `backend/routes/analysis_runs.py` | Exposes DB-backed runtime analysis routes | Runtime analysis API | Keep runtime routes DB-only and do not import artifact replay services. |
| `backend/routes/analysis_replay.py` | Exposes `/api/replay/analysis-runs` artifact replay routes | Explicit artifact replay API | Keep artifact replay behind the replay prefix and explicit write-mode guard. |
| `backend/services/analysis_artifact_service.py` | Artifact-backed analysis run read/write and comparison model | Replay/import/export source | Keep domain language, restrict live authority role. |
| `backend/services/anomaly_artifact_service.py` | Artifact-backed anomaly review workbench source | Future `QualitySignal` import/evaluation source | Do not prematurely create `QualitySignal`; document future migration. |
| `backend/services/review_runtime_context_service.py` / `SubmissionAnalysisQueueLink` | Provides review runtime link and trace context through direct PCF submission/activity to analysis queue links, with `ValidationLog` fallback | Anti-corruption boundary for cross-domain review context | Keep link-only and trace consumers behind this service; do not let callers query the link table directly. |
| `backend/services/review_queue_projection_service.py` / `backend/services/review_queue_service.py` | Builds internal review queue projection shape, can adapt it to the legacy flat response, and persists `ValidationLog` rows | Compatibility projection and bridge support | Do not treat `ValidationLog` as canonical review state; runtime status overlay must resolve through `ReviewRuntimeContextService`; the canonical governance review queue route now returns the bridge-free read view after frontend consumers adopted the projection contract. |
| `backend/services/governance_service.py` | Mutates `Submission.workflow_status` and resolves linked analysis review items through `ReviewRuntimeContextService` | Governance command orchestration | Keep compatibility behavior, but avoid bypassing `AnalysisReviewCommandService`. |
| `AuditTrail` / `backend/services/integrity_commit_service.py` / `backend/services/governance_service.py:verify_integrity` | Preserves and verifies accepted-submission integrity evidence | `AuditTrail` is the canonical commit record; `AuditLog` is retired | `verify_integrity` reads `AuditTrail` only and keeps the public live-state compatibility check. `integrity_commit_service` also exposes a stored-snapshot verification helper for re-hashing `AuditTrail.snapshot_json` directly. Approval no longer writes `AuditLog`, the committed review trace reads through `ReviewRuntimeContextService`, and the `audit_logs` table is removed by a dedicated retirement migration. New approvals write `pcf_committed_payload.v2`; historical v1 payloads remain live-verifiable through stored-schema dispatch. |
| `backend/services/accepted_emission_eligibility_service.py` | Read-only eligibility guard for future `AcceptedEmission` creation | Future accepted-emission command precondition | Does not create rollup authority; reads review runtime links through `ReviewRuntimeContextService`, then checks accepted submission state, review-event projection, and applied-result presence. |
| `AcceptedEmission` / `backend/services/accepted_emission_command_service.py` / `backend/routes/accepted_emissions.py` | Creates accepted-emission records from eligible reviewed submissions and exposes Tier-0 eligibility preview plus explicit promotion | First rollup-eligible emission authority | Creation is guarded by eligibility checks; rollup consumes `AcceptedEmission` rows. Promotion remains an explicit Tier-0 command, not an automatic governance side effect; bodyless promotion uses the authenticated actor and server timestamp fallback. |
| `backend/services/rollup_service.py` | Reads latest `AcceptedEmission` rows and recursively sums BOM quantities | Live rollup read model | Do not reintroduce `Submission.total_tco2eq` fallback; reproducible writes belong to `RollupSnapshotCommandService`. |
| `RollupSnapshot` / `RollupSnapshotItem` / `RollupSnapshotStatusEvent` / `DecisionReceipt` / `DecisionAttempt` / `backend/services/rollup_snapshot_command_service.py` / `backend/services/decision_evidence_service.py` / `backend/services/rollup_receipt_policy_hash_service.py` / `backend/routes/rollup_snapshots.py` | Freezes which accepted emissions and BOM quantities produced a rollup result | Reproducible rollup authority | Creation, `DRAFT -> READY_FOR_REVIEW`, `READY_FOR_REVIEW -> APPROVED`, pre-publication approval revocation, `APPROVED -> PUBLISHED`, and post-publication `PUBLISHED -> RETRACTED` / `PUBLISHED -> SUPERSEDED` are exposed through Tier 0 routes and remain behind the command service. Supersede events record `replacement_snapshot_id`; approve, publish, retract, and supersede events now receive implementation-bound receipts that hash their input/result payloads and v0 policy/action-gate fingerprints. Authenticated approve/publish/retract/supersede 403 attempts and receipt-covered authority command guard 409 attempts write `DecisionAttempt`; anonymous 401 requests do not. `DecisionEvidenceService` provides a read-only timeline projection over receipt and attempt metadata without creating a new authority table. |
| `XResolutionTask` / `backend/services/x_resolution_service.py` | Tracks material resolution work and AI assist packet context | X-resolution task authority, not final governance id authority | New material tasks store packet input snapshots, packet reads require those snapshots, and PCF runtime task creation reads review items directly. `validation_log_id` remains compatibility metadata only. |
| `alembic.ini` / `backend/alembic` | Schema migration control plane for current backend metadata | Explicit migration path for deployment schema changes | Treat the metadata baseline as a starting point. Future schema changes should be represented as Alembic revisions before removing startup compatibility. |
| `frontend/src/components/dashboard/injectionWorkflowModel.ts` | Executable demo/scenario model | Non-authoritative scenario prototype | Useful for UX and scenario validation, not live backend authority. |

## Schema Migration Control Plane

Alembic now owns the explicit migration control plane for backend schema changes.

The current baseline revision creates the SQLAlchemy metadata tables used by the backend, including the emerging runtime authority objects such as `AnalysisRun`, `AcceptedEmission`, and `RollupSnapshot`.

Current cutover behavior:

```text
SCHEMA_BOOTSTRAP_MODE=migrations
```

No-env startup runs `alembic upgrade head`, then installs WORM triggers. Legacy startup table sync remains available only with:

```text
SCHEMA_BOOTSTRAP_MODE=legacy
```

Environments that run migrations and trigger setup outside the app process use:

```text
SCHEMA_BOOTSTRAP_MODE=skip
```

Near-term rules:

- new schema changes should be added as explicit Alembic revisions;
- startup `create_all()` and `sync_schema()` should not grow new schema authority;
- removing startup compatibility should be a separate PR with deployment/runtime verification;
- trigger initialization remains outside the baseline revision until the migration path for database-specific trigger behavior is decided.

Startup schema bootstrap is selected by `SCHEMA_BOOTSTRAP_MODE`:

- `migrations` runs `alembic upgrade head` and then trigger initialization. This is the default startup path.
- `legacy` preserves the earlier startup path: `Base.metadata.create_all()`, `sync_schema()`, then trigger initialization. This is an explicit compatibility opt-in.
- `skip` performs no schema or trigger writes. Use it only when migrations and trigger setup are handled outside the app process.

WORM trigger bootstrap source:

`backend/database/worm_triggers.py` is the installed startup trigger source.
The legacy `backend/database/triggers.sql` reference file has been retired and is
not loaded by startup.

`SCHEMA_BOOTSTRAP_MODE=migrations` fails closed when trigger installation fails.
This avoids silently continuing after a replacement failure leaves trigger
defense partially installed.
`SCHEMA_BOOTSTRAP_MODE=legacy` is warning-compatible and returns startup control
to the app. Because MySQL trigger DDL is not transactionally rolled back, legacy
mode can continue after an existing trigger has been dropped but not recreated.

Deletion and retirement tracking:

Runtime cutover does not mean immediate deletion. The active retirement list lives in `docs/architecture/runtime-authority-deletion-candidates.md`.
Deletion work proceeds through retirement waves tracked in that registry. A wave
is not a blanket deletion PR; only candidates with satisfied delete conditions
and green protecting tests can move to retired.

The backend Docker image uses the backend directory as its build context, so migration startup resolves Alembic from the backend app root. `backend/alembic.ini` is copied into that image, while the repository-root `alembic.ini` remains available for root-level local tooling.

## Policy Invariants

These invariants should remain true during the migration.

| Invariant | Meaning |
|---|---|
| Initial observations are immutable | `InitialAnalysisResult` records the first automatic observation and must not be rewritten by human review. |
| Review decisions are append-only | Human or policy decisions are recorded as `AnalysisReviewEvent`, not by overwriting initial observations. |
| Applied results do not replace initial results | `AnalysisAppliedResult` records the reviewed runtime value for a queue item. It does not mutate `InitialAnalysisResult`. |
| Bridge state is not canonical decision state | `ValidationLog` may link legacy and runtime objects, but current review state is projected from review events or explicit runtime state. |
| Artifacts are not live authority by default | Artifact rows may be imported or replayed, but they do not become runtime decisions without an explicit command/import path. |
| Accepted submission is not necessarily rollup authority | Rollup eligibility belongs to `AcceptedEmission`; accepted submissions alone are not rollup inputs. |

Near-term review-state projection rule:

```text
if latest AnalysisReviewEvent exists:
  current review_status / resolution_status = latest event state
else:
  current review_status / resolution_status = AnalysisReviewQueueItem initial state
```

`ValidationLog.status` must not override this projection.

## Enforcement Model

This document is not meant to be the enforcement mechanism by itself.

The document names the risks. It does not prevent violations alone.

Enforcement should happen in layers:

```text
Layer 1: Documentation
Name the authority risks and migration direction.

Layer 2: PR checklist
Force each change to state whether it creates or changes live authority.

Layer 3: Tests
Make important authority violations fail automatically.

Layer 4: Code boundaries
Hide dangerous write paths behind command services and explicit import paths.
```

The current document mainly provides Layer 1. The next migration work should add Layer 2 and Layer 3 before large refactors.

Without those layers, urgent implementation pressure can bypass the architecture:

```text
documentation only
-> "it works for now" wins
-> live authority leaks into pcf.py, artifact services, or ValidationLog
-> the migration boundary becomes unclear again
```

Therefore, the first stabilization target is not a large rewrite. The first stabilization target is to turn the document into a review and test gate.

Required follow-up actions:

```text
1. Link this document from the architecture index or README.
2. Add an architecture impact checklist to PR descriptions.
3. Add decision trace tests.
4. Add negative transition tests.
5. Keep live review writes behind AnalysisReviewCommandService or explicit wrappers.
```

The intended outcome is:

```text
The document identifies the risk.
The PR checklist makes people acknowledge the risk.
The tests make violations visible.
The command boundary makes violations harder to write accidentally.
```

## Guardrails For New Work

These are the rules that should protect the transition.

### Guardrail 1: protect live decision writes

Any new live review decision must go through `AnalysisReviewCommandService` or a service that deliberately wraps it.

A wrapping service is acceptable only if it preserves the same command boundary:

- it calls `AnalysisReviewCommandService`,
- it does not insert `AnalysisReviewEvent` directly,
- it does not bypass transition validation,
- it derives reviewer identity from authenticated runtime context when possible,
- it derives live applied-result `applied_by` identity from authenticated runtime context,
- it keeps review decisions append-only.

Do not directly insert `AnalysisReviewEvent` from:

- route handlers,
- frontend demo code,
- artifact readers,
- generator code,
- `pcf.py`,
- ad hoc governance helpers.

### Guardrail 2: never mutate initial observations

`InitialAnalysisResult` represents the first automatic observation. Human review may create `ReviewEvent` and `AnalysisAppliedResult`, but must not rewrite the initial observation.

### Guardrail 3: keep artifact authority explicit

Artifact data is useful and should remain useful. But artifact data is not live runtime authority until it passes through an explicit importer or runtime command.

`/api/analysis-runs` is DB-only. Artifact replay access uses
`/api/replay/analysis-runs` and must not be treated as the production authority
model.

Runtime command paths must not silently change their authority model because a
replay source is configured.

Dashboard inspection/demo mode is also explicit. `NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE=true` enables inspection fallback data; the default dashboard mode is live so demo rows do not silently mask missing backend wiring. The dashboard client component references `process.env.NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE` directly so Next.js can inline the public build-time value, and Docker Compose passes the same value as a frontend build arg with a `false` default. In live mode, the dashboard waits for auth hydration and redirects unauthenticated sessions to `/login`; inspection mode is the only frontend bypass for local/demo review. The governance dashboard also uses API rows or an empty table in live mode instead of substituting demo submissions when live rows are missing.

### Guardrail 4: keep bridge authority limited

`ValidationLog` may carry links and compatibility payloads. It must not become the canonical source for:

- current review state,
- review decision trace,
- applied result,
- accepted emission.

### Guardrail 5: keep rollup source on accepted emissions

`RollupService` reads `AcceptedEmission`, not accepted `Submission.total_tco2eq`.

Do not reintroduce a submission-total fallback. The remaining target is:

```text
AcceptedEmission -> RollupSnapshotItem -> RollupSnapshot
```

### Guardrail 6: no new policy object without a test

Future objects such as `AcceptedEmission`, `QualitySignal`, `RollupSnapshot`, `CatalogDecision`, and `EvidenceArtifact` are valid architecture concepts.

They should not become DB tables or services until there is a concrete test that explains the transition they protect.

## Deferred Decisions

These decisions are real, but should not be forced into the first migration PR.

### AcceptedEmission

Future purpose:

```text
The first emission value eligible for rollup.
```

Current implementation:

```text
AcceptedEmissionCommandService
-> AcceptedEmission
-> RollupService
```

Known problem:

The prior substitute mixed claim state, calculation output, review status, and rollup eligibility.

Remaining trigger:

Rollup needs reproducible historical outputs that freeze the accepted-emission set and BOM quantities.

### QualitySignal

Future purpose:

```text
Automatic observation that something needs attention.
```

Current temporary substitutes:

- anomaly artifacts,
- review queue item reasons,
- unresolved material/X Resolution paths,
- frontend anomaly demo rows.

Trigger to implement:

Anomaly and other quality observations need to enter the same review/issue pipeline through DB-backed runtime state.

### RollupSnapshot

Future purpose:

```text
Immutable record of which accepted emissions and BOM quantities produced a rollup result.
```

Current implementation:

```text
RollupSnapshotCommandService
-> RollupSnapshotItem
-> RollupSnapshot
-> READY_FOR_REVIEW
-> APPROVED
-> revoke-approval to READY_FOR_REVIEW
-> PUBLISHED
-> RETRACTED
-> SUPERSEDED with replacement_snapshot_id
-> RollupSnapshotStatusEvent
-> DecisionReceipt for READY_FOR_REVIEW -> APPROVED
-> DecisionReceipt for APPROVED -> PUBLISHED
-> DecisionReceipt for PUBLISHED -> RETRACTED
-> DecisionReceipt for PUBLISHED -> SUPERSEDED
```

Remaining trigger:

Rollup snapshots need stronger publication guards and post-publication correction semantics.

Publication policy:

```text
APPROVED is an internal approval state and may be revoked before publication.
PUBLISHED is an official reference state and must not transition back to APPROVED or READY_FOR_REVIEW.
RETRACTED is a post-publication correction state for an official reference snapshot that should no longer be used as current authority.
SUPERSEDED is a post-publication correction state for an official reference snapshot that has been replaced by another PUBLISHED snapshot.
The current publish guard is status == APPROVED and every snapshot item source AcceptedEmission still has lifecycle_status == CREATED; unresolved issue checks, factor/rule pin checks, export package creation, and external submission metadata remain future guards.
The current correction paths are PUBLISHED -> RETRACTED with a required reason and PUBLISHED -> SUPERSEDED with a required reason plus replacement_snapshot_id; revision flows remain future work.
```

### DecisionReceipt

Current purpose:

```text
Minimal evidence that an official runtime transition was allowed and recorded.
```

Current implementation:

```text
RollupSnapshot READY_FOR_REVIEW -> APPROVED
-> RollupSnapshotStatusEvent
-> DecisionReceipt(action=rollup_snapshot.approve)

RollupSnapshot APPROVED -> PUBLISHED
-> RollupSnapshotStatusEvent
-> DecisionReceipt(action=rollup_snapshot.publish)

RollupSnapshot PUBLISHED -> RETRACTED
-> RollupSnapshotStatusEvent
-> DecisionReceipt(action=rollup_snapshot.retract)

RollupSnapshot PUBLISHED -> SUPERSEDED
-> RollupSnapshotStatusEvent(replacement_snapshot_id)
-> DecisionReceipt(action=rollup_snapshot.supersede)
```

`DecisionReceipt` v0 is intentionally `implementation_bound`. It records the
actor, subject, status event, input payload hash, result payload hash, and
policy/action-gate hashes for successful rollup approve, publish, retract, and
supersede transitions. `RollupReceiptPolicyHashService` builds those hashes from
the implementation-bound v1 authz descriptor plus rollup command guard
descriptors. This is a deterministic v0 fingerprint of the code-bound policy
identity, not a replayable policy catalog bundle. It does not replace
`RollupSnapshotStatusEvent`, does not write DENY receipts, and does not claim
policy-bundle replay. Read-only routes expose the recorded rollup publish
receipt, the snapshot receipt history by snapshot id, and a
`current_implementation_fingerprint` verification view that compares stored
policy/action-gate hashes with the hashes generated by the current code. They
return stored hashes and metadata, not the input or result payload bodies.
ActionGatePolicy, policy catalog binding, backfill for historical null hashes,
and replay/verify against versioned policy bundles remain future work.

### DecisionAttempt

Current purpose:

```text
Minimal audit evidence that an authenticated actor attempted an authority action
that did not transition state.
```

Current implementation:

```text
Authenticated actor without rollup_snapshot approve/publish/retract/supersede permission
-> POST /api/rollup-snapshots/{snapshot_id}/{authority-action}
-> HTTP 403
-> DecisionAttempt(action=rollup_snapshot.{authority-action}, outcome=DENY, deny_stage=AUTHZ)

Authenticated actor with rollup_snapshot approve/publish/retract/supersede permission
-> POST /api/rollup-snapshots/{snapshot_id}/{authority-action}
-> command guard rejects the transition
-> HTTP 409
-> DecisionAttempt(action=rollup_snapshot.{authority-action}, outcome=DENY, deny_stage=COMMAND_GUARD)

GET /api/rollup-snapshots/{snapshot_id}/decision-attempts
-> recorded DecisionAttempt metadata for that snapshot
```

`DecisionAttempt` v1 is intentionally narrower than `DecisionReceipt`. It is not
a receipt for a completed transition, does not reference
`RollupSnapshotStatusEvent`, and does not hash command input payloads. Anonymous
401 requests do not write rows. The command guard scope is limited to rollup
approve, publish, retract, and supersede status/precondition rejects. Other
command guard denials, validation failures, missing-resource 404s, and
all-action audit coverage remain future work. The read route returns stored
metadata only, not request bodies.

### DecisionEvidence timeline

Current purpose:

```text
One read surface for the evidence already recorded for a rollup snapshot.
```

Current implementation:

```text
GET /api/rollup-snapshots/{snapshot_id}/decision-evidence
-> DecisionReceipt metadata with evidence_type=receipt
-> DecisionAttempt metadata with evidence_type=attempt
-> sorted by created_at
```

`DecisionEvidenceService` is a read-only projection. It does not introduce
`DecisionEvent`, does not reclassify DENY as a receipt, and does not hash request
bodies. Its purpose is to let consumers inspect the current evidence surface for
a snapshot without manually stitching `/decision-receipts` and
`/decision-attempts` together.

### Artifact API split

Future purpose:

```text
Make runtime analysis APIs DB-backed by default and expose artifact replay/import explicitly.
```

Current temporary substitute:

```text
ANALYSIS_ARTIFACT_WRITE_MODE=replay|test
```

With no environment override, `/api/analysis-runs` reads and writes DB-backed
runtime state scoped to the default runtime bundle, `pcf_runtime`.

Both read and write dependencies resolve their bundle through
`AnalysisRuntimeService.bundle_id_from_environment()`. `ANALYSIS_RUNTIME_BUNDLE_ID`
is the preferred explicit override; `ANALYSIS_DB_BUNDLE_ID` remains a legacy
fallback for environments that still need to inspect a non-default DB bundle.
DB-imported synthetic/demo bundles are not returned by the live
`/api/analysis-runs` route unless an override explicitly selects that bundle.

Artifact reads are available through the explicit `/api/replay/analysis-runs`
route owned by `backend/routes/analysis_replay.py`. Artifact writes still require explicit
`ANALYSIS_ARTIFACT_WRITE_MODE=replay|test`.

Trigger to implement:

Production profile or tests need to prove that runtime review commands cannot accidentally write artifact-backed state.

Future direction:

- runtime analysis APIs read/write DB-backed runtime state,
- artifact APIs expose replay/import/export explicitly,
- `/api/replay/analysis-runs` owns analysis artifact replay access,
- `backend/routes/analysis_runs.py` stays free of artifact service imports,
- runtime write commands do not target artifact storage.

### ValidationLog removal or rename

Future purpose:

```text
Remove or rename the bridge once Submission and analysis runtime objects have a direct, stable association.
```

Current temporary role:

```text
Legacy Bridge Plane object.
```

Trigger to implement:

All consumers can resolve submission-to-analysis links without `ValidationLog`.

## First PR Shape

The first PR should be documentation-only or nearly documentation-only.

Goal:

```text
Make the transitional architecture explicit without changing runtime behavior.
```

Suggested changes:

1. Add or refine this document.
2. Link it from `docs/architecture/README.md` only after the draft language is accepted.
3. Add an architecture impact checklist to PR descriptions or a lightweight contributor note.

Suggested PR checklist:

```markdown
## Architecture impact

- Policy fact changed:
- Fact kind: claim / observation / decision trace / applied value / bridge / artifact / scenario
- Plane touched: Runtime Authority / Replay Artifact / Legacy Bridge
- New live authority created? yes/no
- If yes, command service used:
- Initial observation mutated? yes/no
- Artifact/demo state made runtime-authoritative? yes/no
- Bridge state treated as canonical? yes/no
- Tests added or updated:
- Negative test needed? yes/no
- Deferred decision affected:
```

## Second PR Shape

The second PR should add trace tests before large refactors.

### Test 1: PCF submit creates runtime analysis and bridge

Name:

```text
test_pcf_submit_creates_runtime_analysis_and_bridge
```

Behavior to lock:

```text
PCF submit
-> Submission exists
-> ActivityData exists
-> AnalysisRun exists
-> InitialAnalysisResult exists
-> AnalysisReviewQueueItem exists
-> ValidationLog carries synthetic_bundle_id / analysis_run_id / queue_item_id
```

Purpose:

This proves the current bridge from live PCF submission into DB-backed analysis runtime exists before refactoring `pcf.py`.

### Test 2: governance approve resolves linked analysis review items

Name:

```text
test_governance_approve_resolves_linked_analysis_review_items
```

Behavior to lock:

```text
Governance approve
-> Submission.workflow_status == ACCEPTED
-> linked ValidationLog rows are found
-> AnalysisReviewCommandService resolves the linked queue items
-> AnalysisReviewEvent(action=APPROVE_SUBMISSION) exists
-> AnalysisAppliedResult exists
```

Purpose:

This proves governance approval writes decision trace through the review command boundary instead of relying only on submission status.

### Test 3: request evidence cannot create applied result

Name:

```text
test_request_evidence_does_not_allow_applied_result
```

Behavior to lock:

```text
Review command with action=REQUEST_EVIDENCE
-> AnalysisReviewEvent exists
-> resolution_status == RFI_PENDING
-> AnalysisAppliedResult does not exist
-> command with applied_result is rejected
```

Purpose:

This proves review transition rules prevent unresolved decisions from becoming reviewed runtime values.

### Test 4: ValidationLog status is not canonical review state

Name:

```text
test_validation_log_status_does_not_override_review_event_projection
```

Behavior to lock:

```text
ValidationLog.status changes
-> projected analysis review state still follows latest AnalysisReviewEvent
```

Purpose:

This prevents bridge state from becoming canonical state again.

### Test 5: review decision does not mutate initial analysis result

Name:

```text
test_review_decision_does_not_mutate_initial_analysis_result
```

Behavior to lock:

```text
InitialAnalysisResult exists
-> review event and applied result are created
-> InitialAnalysisResult raw_value / normalized_value remain unchanged
```

Purpose:

This protects automatic observations from being overwritten by human or policy review.

### Test 6: artifact source does not act as live runtime authority

Name:

```text
test_artifact_source_does_not_act_as_live_runtime_authority
```

Behavior to lock:

```text
Artifact source is enabled for replay/demo access
-> artifact rows can be read as replay data
-> live review command authority is not silently redirected to artifact storage
-> runtime command tests still prove DB-backed command behavior when runtime mode is required
```

Purpose:

This prevents artifact access switches from turning replay state into implicit
production authority.

## Later PR Sequence

After the documentation and trace tests exist, migrate in small steps:

1. Add trace tests and negative transition tests.
2. Tighten reviewer identity so live review actions derive reviewer identity from authenticated user context, not arbitrary payload.
3. Clarify analysis source policy so runtime DB access and artifact replay access are explicit.
4. Extract `PcfSubmissionCommandService` while preserving behavior.
5. Remove or policy-label temporary hardcoded inputs such as `raw_input_data=100.0`.
6. Limit `ValidationLog` usage to bridge/projection responsibilities.
7. Keep `AcceptedEmission` creation behind the command service and eligibility guard.
8. Keep rollup on `AcceptedEmission` and create reproducible `RollupSnapshot` records through the snapshot command service.
9. Fold anomaly artifacts into `QualitySignal` only when there is a concrete import/review path.

## Non-Goals For This Plan

- Do not split the repository into three new packages.
- Do not rename `ValidationLog` in the first PR.
- Do not delete `AnalysisArtifactService`.
- Do not create `QualitySignal` tables yet.
- Do not bypass `RollupSnapshotCommandService` for snapshot writes.
- Do not mutate `RollupSnapshotItem` rows when revoking approval; revoke only changes status.
- Do not model post-publication correction as a direct transition back to `APPROVED` or `READY_FOR_REVIEW`.
- Do not retract a published snapshot without an explicit reason.
- Do not supersede a published snapshot without an explicit reason and a replacement snapshot that is already `PUBLISHED`.
- Do not reintroduce a `Submission.total_tco2eq` fallback into `RollupService`.
- Do not make frontend injection scenarios authoritative.
- Do not make the generator import backend runtime modules.
- Do not expand `Submission.total_tco2eq` into a stronger rollup authority.
- Do not remove startup `create_all()` / `sync_schema()` in the same PR that introduces the Alembic baseline.

## Decision Rule

When reviewing a future PR, ask these questions first:

```text
1. What policy fact does this PR create, change, or project?
2. Is that fact claim, observation, decision trace, applied value, bridge state, artifact, or scenario state?
3. If it is live authority, does it go through the runtime command boundary?
4. Does it make artifact/demo data look like production authority?
5. Does it make bridge state look canonical?
6. Does it move the system toward the architecture spine without forcing deferred objects too early?
```

If the answer to questions 3, 4, or 5 is wrong, the PR is probably moving in the wrong direction even if the UI still works.

## One-Sentence Summary

```text
Do not declare a single SSOT yet; identify the policy fact being changed, protect live authority writes through runtime command boundaries, keep artifacts explicit, keep bridges temporary, and implement future policy objects only when tests prove they are needed.
```
