# G4 Synthetic Review Runtime Links Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make generated synthetic anomaly data create and import `submission_analysis_queue_links` so `ReviewRuntimeContextService` exercises the direct-link path instead of silently relying on `ValidationLog` fallback.

**Architecture:** Add a new `review_context` artifact role that depends on both seed data and analysis runtime artifacts. The generator emits deterministic link rows without DB-owned `link_id`; a dedicated importer persists links using the model's natural unique key.

**Tech Stack:** Python, SQLAlchemy, JSONL synthetic artifacts, existing synthetic generator/importer test harness.

**Status:** Generator emission and manifest validation are complete. The backend importer now imports `review_context` JSONL rows into `submission_analysis_queue_links` after seed and analysis artifacts are loaded. Optional CLI wiring remains deferred.

---

## Current Code Facts

- `backend/database/models.py` defines `SubmissionAnalysisQueueLink.link_id` as an autoincrement integer primary key. Generated artifacts must not include `link_id`.
- The same model requires `created_at = Column(String(32), nullable=False)`. Generated/imported rows must include it.
- The natural key is `sub_id`, `synthetic_bundle_id`, `analysis_run_id`, and `queue_item_id`, enforced by `uq_submission_analysis_queue_links_queue_item`.
- `ReviewRuntimeContextService.list_links_for_submission()` checks direct `SubmissionAnalysisQueueLink` rows first, then falls back to `ValidationLog` only when no direct rows exist.
- The generator already creates stable runtime IDs:
  - `analysis_run_id`: `AR-0001`
  - `initial_result_id`: `IAR-0001`, `IAR-0002`, ...
  - `queue_item_id`: `RQ-0001`, `RQ-0002`, ...
- Existing analysis artifacts live under `artifacts/analysis/*.jsonl`; seed CSV import and analysis JSONL import are currently separate flows.

## Target Artifact

Path:

```text
artifacts/review_context/submission_analysis_queue_links.jsonl
```

Each row:

```json
{
  "sub_id": 9201,
  "act_id": 9201,
  "synthetic_bundle_id": "anomaly_mvp_v1",
  "analysis_run_id": "AR-0001",
  "initial_result_id": "IAR-0001",
  "queue_item_id": "RQ-0001",
  "field_path": "activity_data.total_power",
  "source": "synthetic_generator",
  "created_at": "2026-05-29T10:00:04"
}
```

Rules:

- Do not emit `link_id`; the database owns it.
- Use deterministic existing runtime IDs. Do not mint a separate link identifier.
- Use `source = "synthetic_generator"` as the testable proof that the result came from the direct synthetic link artifact, not `ValidationLog` fallback.
- Use a deterministic timestamp, preferably the linked review queue item's `created_at`.
- Do not treat equal `sub_id` and `act_id` values as a contract. Some generated fixtures may happen to use the same integer for both, but importer validation must look up `ActivityData` by `act_id` and then verify that activity's `sub_id`.

## Role And Manifest Shape

- Add a new role: `review_context`.
- Do not put this artifact under `db_seed`; it depends on both seed rows and analysis runtime rows.
- Add `review_context` to `output_contract` only when at least one link row is emitted.
- Add manifest metadata for `review_context_files`, mirroring existing role file lists.
- Add artifact metadata:
  - `artifact_id`: `submission_analysis_queue_links`
  - `role`: `review_context`
  - `format`: `jsonl`
  - `path`: `artifacts/review_context/submission_analysis_queue_links.jsonl`
  - `import_target`: `submission_analysis_queue_links`
  - `depends_on`: `["submissions", "activity_data", "analysis_runs", "initial_analysis_results", "review_queue_items"]`

## Implementation Steps

- [ ] Update `tools/synthetic_data/schema.py`.
  - [ ] Add `REVIEW_CONTEXT_HEADERS`.
  - [ ] Add `REVIEW_CONTEXT_FILES`.
  - [ ] Header order must be:
    - `sub_id`
    - `act_id`
    - `synthetic_bundle_id`
    - `analysis_run_id`
    - `initial_result_id`
    - `queue_item_id`
    - `field_path`
    - `source`
    - `created_at`

- [ ] Update `tools/synthetic_data/generator.py`.
  - [ ] Import the new review context schema constants.
  - [ ] Add `review_context` support to `import_target_for()`.
  - [ ] Add `submission_analysis_queue_links` dependencies to `dependencies_for()`.
  - [ ] Add a link-building helper that reuses generated seed and analysis rows.
  - [ ] Map `monthly_observation` initial results through `monthly_observed.csv` back to seed submission/activity rows.
  - [ ] Map `field_value` targets like `ACT-9203.total_power` only when the referenced `activity_data` row exists.
  - [ ] Skip unresolved analysis queue items instead of inventing seed rows.
  - [ ] For `anomaly_mvp_v1`, expect link rows for `RQ-0001` and `RQ-0003` only.
  - [ ] Write both CSV role output and JSONL artifact output when links exist.
  - [ ] Render CSV and JSONL from the same in-memory link row list; do not build the two formats through separate code paths that can drift.
  - [ ] Add `review_context` to `output_contract` only when links exist.

- [ ] Update `tools/synthetic_data/manifest_validator.py`.
  - [ ] Add `submission_analysis_queue_links` to `SUPPORTED_ARTIFACT_SCHEMAS`.
  - [ ] Ensure the schema recognizes the new `review_context` artifact without weakening validation for existing artifacts.

- [x] Add `backend/services/review_context_artifact_importer.py`.
  - [x] Validate the bundle manifest with `validate_manifest_bundle()`.
  - [x] Locate `artifacts/review_context/submission_analysis_queue_links.jsonl`.
  - [x] Require artifact role `review_context` and artifact id `submission_analysis_queue_links`.
  - [x] Validate each row's `synthetic_bundle_id` matches the manifest bundle id.
  - [x] Validate referenced `Submission`, `ActivityData`, `AnalysisRun`, `InitialAnalysisResult`, and `AnalysisReviewQueueItem` rows exist.
  - [x] Look up `ActivityData` by `row["act_id"]`, not by `sub_id`.
  - [x] Validate the found activity's `sub_id == row["sub_id"]`.
  - [x] Treat equality between `act_id` and `sub_id` as incidental fixture data, not as proof of relationship.
  - [x] Validate `field_path` has the shape `activity_data.<column>` for G4.
  - [x] Validate `<column>` is an actual supported `ActivityData` field for review context links.
  - [x] For artifact schema `1.0`, reject links whose `field_path` points at a null activity value; a trace link should point at a verifiable concrete value.
  - [x] Validate the queue item points at the same `initial_result_id`.
  - [x] Validate all rows before commit, or rollback on any row error, so malformed bundles cannot partially persist links.
  - [x] Upsert by natural key:
    - `sub_id`
    - `synthetic_bundle_id`
    - `analysis_run_id`
    - `queue_item_id`
  - [x] Do not use `db.merge()` for link rows; it keys on primary key and would not make no-`link_id` imports idempotent.
  - [x] Return an import result with `record_counts["submission_analysis_queue_links"]`.

- [ ] Add optional CLI `backend/tools/import_review_context_artifacts.py`.
  - [ ] Match the style of `backend/tools/import_analysis_artifacts.py`.
  - [ ] Keep it separate from seed import so import order remains explicit: seed, analysis, review context.

## Tests

- [ ] Update `tools/tests/test_analysis_run_pipeline.py`.
  - [ ] Assert `anomaly_mvp_v1` output contract includes `review_context`.
  - [ ] Assert `manifest["review_context_files"]` lists `submission_analysis_queue_links.csv`.
  - [ ] Assert the JSONL artifact exists under `artifacts/review_context/`.
  - [ ] Assert artifact metadata has role, import target, and dependencies listed above.
  - [ ] Assert generated rows do not contain `link_id`.
  - [ ] Assert generated rows contain `created_at`.
  - [ ] Assert generated sources are all `synthetic_generator`.
  - [ ] Assert generated queue ids are exactly `RQ-0001` and `RQ-0003`.
  - [ ] Assert generated field paths are `activity_data.total_power` and `activity_data.total_lng`.
  - [ ] Assert generated CSV and JSONL rows normalize to the same records.
  - [ ] Keep `review_smoke` without `review_context` when no analysis rows exist.

- [x] Add `backend/tests/test_review_context_artifact_importer.py`.
  - [x] Generate an `anomaly_mvp_v1` run.
  - [x] Import seed artifacts.
  - [x] Import analysis artifacts.
  - [x] Import review context artifacts.
  - [x] Assert two `SubmissionAnalysisQueueLink` rows are persisted.
  - [x] Call `ReviewRuntimeContextService.list_links_for_submission()` for linked submissions.
  - [x] Assert returned link source is `synthetic_generator`.
  - [x] Assert returned queue id and field path match the generated link.
  - [x] Re-run review context import and assert row count stays stable.
  - [x] Add a negative case where a missing queue item or mismatched bundle id raises before commit.
  - [x] Add a negative case where `act_id` exists but belongs to a different `sub_id`; assert import raises before commit.
  - [x] Add a negative case where `field_path` has an unknown activity column such as `activity_data.total_pwoer`; assert import raises before commit.
  - [x] Add a negative case where `field_path` points at a null activity value; assert import raises before commit for schema `1.0`.
  - [x] Add an atomicity assertion: when a bundle contains one valid row followed by one invalid row, no new `SubmissionAnalysisQueueLink` rows remain after the failed import.

- [ ] Keep existing direct-link service tests passing.
  - [ ] `backend/tests/test_review_runtime_context_service.py`
  - [ ] `backend/tests/test_runtime_authority_boundaries.py`

## Verification Commands

Use the repo-local venv if present. On this Windows machine, global `python` may be a WindowsApps alias.

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_analysis_run_pipeline.py backend\tests\test_review_context_artifact_importer.py backend\tests\test_synthetic_artifact_importer.py backend\tests\test_analysis_artifact_importer.py
.\.venv\Scripts\python.exe -m pytest backend\tests\test_review_runtime_context_service.py backend\tests\test_runtime_authority_boundaries.py
```

If no repo-local venv exists, bootstrap one with the bundled Codex runtime Python before installing test dependencies.

## Done Criteria

- Generated anomaly fixture includes a `review_context` link artifact with no `link_id` and with non-null `created_at`.
- CSV and JSONL review context outputs are two renderings of the same link rows.
- Import order is explicit: seed data, analysis artifacts, then review context links.
- Review context import is idempotent through the natural unique key.
- Review context import validates link target consistency: `act_id` exists, that activity belongs to `sub_id`, and `field_path` points at a supported non-null activity field.
- A test fails if synthetic direct links are removed and runtime context silently falls back to `ValidationLog`.
- `ValidationLog` remains a legacy bridge/projection fixture, not the synthetic review authority path.
