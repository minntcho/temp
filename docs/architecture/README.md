# Architecture Reading Spine

## Purpose

This directory is the main architecture truth surface for the repository. The project is no longer best understood as a single `calculate_pcf` endpoint plus dashboards. It should be read as a multi-tier PCF governance workflow:

```text
DataRequest
-> SubmissionPackage
-> AnalysisRun
-> NormalizationResult / QualitySignal / XResolutionTask
-> IssueThread
-> ReviewDecision
-> AcceptedEmission
-> RollupSnapshotItem
-> RollupSnapshot
```

The documents in this directory define different parts of that spine. When implementation decisions are unclear, start here before adding new screens, services, or persistence tables.

## Start Here

Read in this order:

1. [multi-tier-workflow-architecture.md](multi-tier-workflow-architecture.md)

   The top-level product and authority spine. It defines the move from a calculator to a governance workflow engine, the common core navigation, tier/data/action/transition permissions, accepted emissions, rollup snapshot items, and append-only governance events.

2. [analysis-run-pipeline.md](analysis-run-pipeline.md)

   The execution spine beneath the product workflow. It defines analysis runs, immutable initial analysis results, review queue items, review events, applied results, and comparison views.

3. [x-resolution-architecture.md](x-resolution-architecture.md)

   The domain resolution spine for unresolved raw entities such as material, supplier, site, product, activity type, and emission factor. `XResolutionTask` is the authoritative object; AI is only a user-requested assist event over an `X Resolution Packet`.

4. [field-review-architecture.md](field-review-architecture.md)

   The earlier field-level review model. Read this as historical context for material alias, numeric outlier, and the review queue migration that originally used `ValidationLog`.

5. [anomaly-review-workbench.md](anomaly-review-workbench.md)

   The anomaly-specific workbench and evidence surface. Read this when touching monthly trend, baseline, anomaly candidate, or quality signal UI.

6. [injection-batch-pipeline.md](injection-batch-pipeline.md)

   The injection workflow used to create repeated synthetic submissions and compare automatic analysis against reviewed/applied results.

7. [synthetic-db-seed-contract.md](synthetic-db-seed-contract.md) and [generator-artifact-contract.md](generator-artifact-contract.md)

   The legacy CSV seed helper contract and canonical generated artifact contract. Read these before changing generated data, DB importers, or scenario packs.

8. [hardcoded-inventory.md](hardcoded-inventory.md)

   Known hardcoded/demo values and cleanup targets.

9. [runtime-authority-transition-plan.md](runtime-authority-transition-plan.md)

   The current migration guardrail for live authority writes, artifact/replay state, and legacy bridge state. Read this before changing PCF submission orchestration, analysis review commands, artifact runtime access, `ValidationLog`, or rollup authority.

10. [review-runtime-context.md](review-runtime-context.md)

    The boundary for cross-cutting review context that now prefers `SubmissionAnalysisQueueLink` and keeps `ValidationLog` only as legacy fallback/id compatibility. Read this before moving link-only consumers, adding direct submission-to-analysis links, or changing review context lookup behavior.

11. [review-queue-projection-contract.md](review-queue-projection-contract.md)

    The backend contract for governance review queue projection. Read this before changing review queue response shape, legacy bridge fields, display payload sources, or `ReviewQueueService.legacy_flat_from_validation_log()`.

12. [validation-log-bridge-retirement.md](validation-log-bridge-retirement.md)

    The Wave 4 scout map for retiring the `ValidationLog` bridge. Read this before changing governance review queue projection, X-resolution packet inputs, accepted-emission eligibility linkage, or any new submission-to-analysis association.

13. [authority-contracts.md](authority-contracts.md)

    The active contract-pinning plan. Defines the Principal/AuthZ contract (action seam, two-layer principal), the integrity commit contract (`build_committed_payload`), and the policy catalog extension point. Read this before touching auth guards, `TierChecker`/`allowed_tiers`, registration, integrity hashing, or `AuditTrail`/`AuditLog`.

## Authority Rules

These rules are the durable design constraints across the docs:

- `SubmissionPackage` is a submitted claim, not a trusted rollup input.
- `AnalysisRun` observes and produces immutable automatic results; it does not rewrite the submitted raw value.
- `QualitySignal` is a signal, not a decision.
- `IssueThread` is a work/communication projection, not the source of truth for the underlying problem.
- `XResolutionTask` owns unresolved governance ID matching; AI does not own final resolution.
- `ReviewDecision` is the authority boundary where a human or approved policy decides.
- `AcceptedEmission` is the first emission value eligible for rollup.
- `RollupSnapshotItem` records exactly which accepted emissions entered a snapshot.
- `RollupSnapshot` is the reproducible rollup result for a product/program/period/version.
- `RollupSnapshotStatusEvent` records append-only status transitions for snapshot governance.
- `GovernanceEvent` is append-only and should be emitted for important transitions and overrides.

## Current Implementation Surface

The current codebase is still mid-migration. Relevant existing surfaces include:

- `backend/routes/analysis_runs.py`: analysis run and review queue APIs.
- `backend/routes/accepted_emissions.py`: Tier-0 eligibility preview and explicit promotion from reviewed submissions into rollup-eligible `AcceptedEmission` rows.
- `alembic.ini` and `backend/alembic/`: schema migration control plane for the current backend metadata baseline.
- `backend/services/analysis_artifact_service.py`: artifact-backed analysis run projection.
- `backend/services/review_runtime_context_service.py`: boundary for review runtime links backed by `SubmissionAnalysisQueueLink` with legacy `ValidationLog` fallback.
- `backend/services/review_queue_projection_service.py`: internal v1 governance review queue projection with a legacy flat adapter.
- `backend/services/review_queue_service.py`: legacy bridge writer and route adapter for the current governance review queue response shape.
- `backend/services/x_resolution_service.py`: material X-resolution tasks with required stored packet input snapshots and runtime review item based task creation.
- `backend/database/models.py`: existing `Submission`, `ActivityData`, `ValidationLog`, `SubmissionAnalysisQueueLink`, and emerging analysis/review models.
- `frontend/src/components/dashboard/ReviewQueuePanel.tsx`: current review queue UI.
- `frontend/src/components/dashboard/TransformationDashboard.tsx`: current transformation/audit UI that should narrow toward comparison/audit.
- `frontend/src/components/dashboard/AnomalyReviewQueuePanel.tsx`: anomaly workbench surface.
- `frontend/src/components/dashboard/AnalysisComparisonPanel.tsx`: analysis comparison surface.

Use the architecture docs to decide whether a new feature belongs in a workflow entity, a projection, a UI filter, or a registry/policy surface.

## Recommended PR Order

Small PRs should move the code toward the spine in this order:

1. Analysis run persistence/import

   Persist imported analysis artifacts into DB-backed `AnalysisRun`, `ReviewQueueItem`, and related models without changing review semantics.

2. Review event and applied comparison

   Make review actions append events, derive applied results, and show initial-vs-applied comparison without mutating initial automatic results.

3. Material-first X Resolution

   Add the first `XResolutionTask` slice for raw material references. Keep AI as a user-requested assist event, not an automatic stage.

4. Issue projection

   Introduce `IssueThread.source_type/source_id` so quality signals, X resolution tasks, evidence requests, and policy exceptions can be shown as tier-specific work items.

5. Accepted emission

   Keep reviewed calculation results promoted into `AcceptedEmission`; keep rollup from reading raw submissions directly.
   Expose promotion as an explicit Tier-0 action so governance approval and rollup eligibility remain auditable separately.

6. Rollup snapshot item

   Keep `RollupSnapshotItem`, `RollupSnapshot` creation, `READY_FOR_REVIEW` transition, `APPROVED` transition, pre-publication approval revocation, `PUBLISHED` transition, and post-publication `RETRACTED`/`SUPERSEDED` transitions behind the snapshot command service and Tier 0 snapshot route so each snapshot records the accepted emissions and BOM quantities used to produce the result. Publishing must also confirm that included `AcceptedEmission` rows are still lifecycle-active, and supersede events must name the replacement snapshot.

7. Core navigation

   Reframe dashboard tabs toward the common core navigation: data, trends/signals, normalization/results, issues, rollups, ledger, and registry.

## Naming Guidance

Prefer domain names that describe authority and lifecycle:

```text
QualitySignal, not anomaly decision
IssueThread, not generic review blob
XResolutionTask, not AI draft job
ReviewDecision, not approval flag
AcceptedEmission, not calculated total
RollupSnapshotItem, not rollup input payload
GovernanceEvent, not audit note
```

When adding new models or pages, name the object by what it authorizes, not by where it appears in the UI.

## Non-Goals

- Do not make AI the center of the workflow.
- Do not create separate apps or top-level products per tier.
- Do not let rollup read unreviewed submissions directly.
- Do not collapse `QualitySignal`, `IssueThread`, and `ReviewDecision` into one table.
- Do not turn `TransformationDashboard` into a catch-all for status, review, AI, and audit.

## One-Sentence Direction

```text
This repository should become a multi-tier PCF governance workflow engine that promotes submitted data into accepted emissions and freezes those accepted emission sets into reproducible rollup snapshots.
```
