# Synthetic Generator Runtime Authority Gap Plan

Status: current tracker. G1 through G5 are complete. Artifact-bundle DB seed import now uses manifest-declared JSONL artifacts; CSV export migration status: complete. The direct CSV seed helper remains explicit legacy compatibility.

Follow-up fixture-level transition note: `docs/superpowers/plans/2026-06-04-fixture-level-interface.md`.

This plan audits the `tools/synthetic_data` generator and backend import path against the runtime authority work that has landed so far: DB-backed analysis runtime, `ReviewRuntimeContextService`, direct review links, X-resolution packet snapshots, review queue projection contracts, and review trace identity planning.

## Purpose

The synthetic generator is not the runtime authority. Its job is to create deterministic artifact bundles that exercise runtime authority paths.

The current generator is not abandoned: it emits manifests, hashes, JSONL artifacts, analysis artifacts, and CSV compatibility files. But the runtime has moved faster than the tooling. This plan records where the tooling still reflects older bridge contracts and which gaps should close first.

## Current Facts

### Generator output is partly modern

The generator writes:

- `manifest.json`;
- `generation_report.json`;
- CSV compatibility exports under `exports/db_seed/`, `exports/source_trace/`, `exports/evaluation/`, and `exports/analysis/`;
- JSONL artifacts under `artifacts/<role>/...`;
- manifest artifact entries with path, format, row count, hash, import target, and dependencies.

This means JSONL artifacts exist and are hashable.

### DB seed import now uses manifest JSONL artifacts

The backend import CLI now enters through `import_synthetic_artifact_bundle()`, which validates the manifest and required db seed artifacts.

The actual artifact-bundle seed import now resolves manifest-declared JSONL paths and delegates to `import_synthetic_seed_artifacts()`.

The direct helper `import_synthetic_seed_run()` reads generated CSV compatibility paths under:

```text
run_dir/exports/db_seed/*.csv
```

It falls back to historical bundles that still have:

```text
run_dir/db_seed/*.csv
```

Therefore the current state is:

```text
JSONL artifacts are produced, validated, and used as the artifact-bundle DB seed import source.
CSV seed files remain compatibility exports and an explicit legacy direct-helper path.
```

### ValidationLog remains a generated fixture

The generator still emits `validation_logs.csv` and `validation_logs.jsonl` with:

```text
log_id
sub_id
raw_input
ai_suggestion
rfi_template_draft
status
```

`rfi_template_draft` still carries the review item display payload. This is now legacy bridge/projection fixture behavior, not the future runtime authority path.

### Direct review runtime links are generated and importable

Runtime has `SubmissionAnalysisQueueLink` and `ReviewRuntimeContextService` prefers direct links before falling back to `ValidationLog`.

The generator now emits a dedicated `review_context` artifact:

```text
review_context/submission_analysis_queue_links.csv
artifacts/review_context/submission_analysis_queue_links.jsonl
```

The review context importer persists those rows into `submission_analysis_queue_links` after seed and analysis artifacts are imported.

That closes G4. Synthetic bundles can now prove the direct-link path without silently relying on the legacy `ValidationLog` fallback.

### Applied result artifacts now carry review_event_id

The generator can emit optional `review_events.jsonl` and `applied_results.jsonl` for analysis review outcomes.

Current `applied_results` records include explicit `review_event_id` linkage, and the analysis artifact importer persists it into `AnalysisAppliedResult.review_event_id`.

That closes G5 for newly generated synthetic artifacts. Older generated bundles without `review_event_id` remain historical compatibility inputs.

### Documentation is split across generations

`generator-artifact-contract.md` says JSON/JSONL are canonical and CSV is compatibility/export.

`synthetic-db-seed-contract.md` now describes generated `exports/db_seed/*.csv` files as direct-helper compatibility, historical `db_seed/*.csv` files as older-bundle fallback, and `ValidationLog.rfi_template_draft` as the legacy seed/import bridge shape.

This is expected during transition, but it must be named: `synthetic-db-seed-contract.md` is now a legacy CSV bridge contract unless and until it is rewritten under the manifest/JSONL contract.

## Priority Principle

Prefer verified runtime authority paths over early file-format cleanup.

```text
Old reader with all runtime paths exercised
>
modern JSONL reader with important runtime paths untested
```

CSV-to-JSONL import is important, but it mostly changes how the importer reads equivalent records. Direct link artifacts and explicit review-event linkage change whether the generated data exercises the authority paths that runtime now depends on.

## Gap List

### G1. Generator/importer authority scout

Purpose:

- record the current gap map;
- avoid treating JSONL emission as sufficient when import still reads CSV;
- avoid treating `ValidationLog` fixtures as runtime authority;
- define implementation order.

This document is G1.

Status: complete.

### G4. Synthetic review runtime link artifact

Purpose:

- ensure imported synthetic data exercises `SubmissionAnalysisQueueLink` and the direct-link path in `ReviewRuntimeContextService`;
- reduce reliance on `ValidationLog` fallback for synthetic authority tests.

Candidate artifact:

```text
submission_analysis_queue_links
```

Minimum fields:

```text
sub_id
act_id
synthetic_bundle_id
analysis_run_id
initial_result_id
queue_item_id
field_path
source
created_at
```

Open design question:

- This artifact points from submitted PCF rows to analysis runtime rows. It may belong under a new `review_context`/`analysis_context` role rather than plain `db_seed`.
- If current importer limitations require CSV bridge output first, emit both compatibility CSV and canonical JSONL, then migrate the importer later.

Success criteria:

- generator emits deterministic direct link rows;
- manifest lists the artifact with row count and hash;
- importer can persist links;
- tests prove `ReviewRuntimeContextService.list_links_for_submission()` uses direct links for generated/imported synthetic data;
- tests can fail if the direct-link path silently falls back to `ValidationLog` for the new fixture.

Status: complete. The implemented artifact omits DB-owned `link_id`, uses the `review_context` role, and is imported through an explicit review context artifact importer.

### G3. Mark synthetic validation logs as legacy bridge fixtures

Purpose:

- explicitly downgrade generated `validation_logs` to legacy projection/fallback fixtures;
- prevent readers from treating `ValidationLog` rows as review authority.

This now follows G4, because direct links give the generator an actual replacement path for link-only context.

Expected result:

```text
ValidationLog fixture = display/legacy bridge input
SubmissionAnalysisQueueLink = primary review runtime link input
```

Status: complete for the current documentation contract. The fixture still exists for compatibility, but active docs now describe it as bridge/projection input rather than review authority.

### G5. Synthetic applied result review_event_id linkage

Purpose:

- align generated analysis review outcome artifacts with future trace identity requirements;
- allow synthetic data to exercise `AnalysisAppliedResult.review_event_id` once runtime schema supports it.

Dependency:

```text
Runtime schema now includes AnalysisAppliedResult.review_event_id.
```

Completed generator/importer work now:

- adds `review_event_id` to `applied_results` artifacts;
- populates it from the review event generated in the same outcome case;
- updates `analysis_artifact_importer` to import it;
- keeps future-valid generated rows explicit about applied-result-to-review-event linkage.

Do not infer historical links. Synthetic generation can produce future-valid data; it does not need to pretend older rows had explicit linkage.

Status: complete for newly generated synthetic artifacts.

### G2. Manifest JSONL DB seed import

Purpose:

- make manifest-declared JSONL artifacts the actual DB seed import source;
- demote `db_seed/*.csv` to compatibility/export/fallback.

This should come after direct-link path validation, so the importer migration moves a better-tested artifact set rather than modernizing an incomplete one.

Success criteria:

- DB seed importer reads artifact paths from `manifest.json`;
- JSONL is the canonical import source;
- CSV files are optional compatibility exports or explicit legacy fallback;
- tests prove JSONL-only bundles can import.

Foundation status:

- `synthetic_artifact_importer` can resolve required `db_seed` JSONL artifact paths from `manifest.json`;
- `synthetic_seed_importer` exposes a parallel JSONL seed artifact import path that reuses the existing DB row builders and validators;
- `import_synthetic_artifact_bundle()` now uses manifest-declared JSONL artifacts as its default DB seed source;
- `import_synthetic_seed_run()` reads generated `exports/db_seed/*.csv` files first and falls back to historical `db_seed/*.csv` files as an explicit legacy direct-helper path.

## Current Order And Remaining Work

```text
Done:
G1. map synthetic generator runtime authority gaps
G2. switch db seed importer from CSV paths to manifest JSONL artifacts
G4. emit/import synthetic review runtime links
G3. mark synthetic validation logs as legacy bridge fixtures
G5. add review_event_id to synthetic applied result artifacts

Pending:
None in this tracker.
```

## Why G4 Before G2

CSV-to-JSONL import is a real cleanup, but it does not by itself exercise new runtime authority paths.

Direct link artifacts do.

If G2 comes first, the repo may have a modern importer while still failing to prove that imported synthetic data can use direct review runtime links. That would make the toolchain look modern while leaving the most important Wave 4 path untested.

The safer sequence is:

```text
1. make all important runtime paths testable with the existing importer;
2. then move the importer to canonical JSONL transport.
```

The repo followed this sequence for G3, G4, G5, and then G2. The remaining follow-up is no longer transport migration; it is any future cleanup that retires or rewrites the legacy CSV seed contract.

## Non-Goals

This plan does not:

- change generator code;
- add new DB schema;
- remove CSV outputs;
- delete or rename `ValidationLog`;
- remove the explicit legacy CSV seed helper immediately;
- infer historical `review_event_id` links for rows generated before explicit linkage existed;
- make synthetic expected effects into governance authority.

## Success Criteria

This tracker is current when the repo records that:

- artifact-bundle DB seed import uses manifest-declared JSONL artifacts as the canonical source;
- CSV seed outputs and the direct CSV helper are legacy compatibility, not artifact-bundle authority;
- synthetic `review_context` artifacts now exercise direct review runtime links with synthetic data;
- `ValidationLog` generated rows are legacy bridge/projection fixtures, not authority;
- `review_event_id` in generated applied result artifacts is explicit for newly generated bundles.
