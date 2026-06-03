# Synthetic Generator Runtime Authority Gap Plan

Status: planning document for the next tools/generator alignment step.

This plan audits the `tools/synthetic_data` generator and backend import path against the runtime authority work that has landed so far: DB-backed analysis runtime, `ReviewRuntimeContextService`, direct review links, X-resolution packet snapshots, review queue projection contracts, and review trace identity planning.

## Purpose

The synthetic generator is not the runtime authority. Its job is to create deterministic artifact bundles that exercise runtime authority paths.

The current generator is not abandoned: it emits manifests, hashes, JSONL artifacts, analysis artifacts, and CSV compatibility files. But the runtime has moved faster than the tooling. This plan records where the tooling still reflects older bridge contracts and which gaps should close first.

## Current Facts

### Generator output is partly modern

The generator writes:

- `manifest.json`;
- `generation_report.json`;
- CSV files under `db_seed/`, `source_trace/`, `evaluation/`, and `analysis/`;
- JSONL artifacts under `artifacts/<role>/...`;
- manifest artifact entries with path, format, row count, hash, import target, and dependencies.

This means JSONL artifacts exist and are hashable.

### DB seed import is still CSV-backed

The backend import CLI now enters through `import_synthetic_artifact_bundle()`, which validates the manifest and required db seed artifacts.

However, the actual DB seed import still delegates to `import_synthetic_seed_run()`, which reads fixed CSV paths under:

```text
run_dir/db_seed/*.csv
```

Therefore the current state is:

```text
JSONL artifacts are produced and validated,
but db seed truth for import still comes from CSV.
```

This is a real gap, but it is not the first implementation gap to close.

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

### Direct review runtime links are not generated yet

Runtime now has `SubmissionAnalysisQueueLink` and `ReviewRuntimeContextService` prefers direct links before falling back to `ValidationLog`.

The generator seed contract does not yet emit a link artifact that proves imported synthetic data can exercise that direct-link path.

That means synthetic imports can still pass through the legacy fallback even though runtime code has moved to a direct-link-first boundary.

### Applied result artifacts do not carry review_event_id

The generator can emit optional `review_events.jsonl` and `applied_results.jsonl` for analysis review outcomes.

Current `applied_results` records include applied result content, but not explicit `review_event_id` linkage.

Future review trace identity work requires explicit applied-result-to-review-event linkage before `pcf_committed_payload.v2` can use canonical review trace refs.

### Documentation is split across generations

`generator-artifact-contract.md` says JSON/JSONL are canonical and CSV is compatibility/export.

`synthetic-db-seed-contract.md` still describes `db_seed/*.csv` and `ValidationLog.rfi_template_draft` as the importer/review queue shape.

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
link_id
sub_id
act_id
synthetic_bundle_id
analysis_run_id
initial_result_id
queue_item_id
field_path
source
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

### G3. Mark synthetic validation logs as legacy bridge fixtures

Purpose:

- explicitly downgrade generated `validation_logs` to legacy projection/fallback fixtures;
- prevent readers from treating `ValidationLog` rows as review authority.

This should happen after G4, because direct links give the generator an actual replacement path for link-only context.

Expected result:

```text
ValidationLog fixture = display/legacy bridge input
SubmissionAnalysisQueueLink = primary review runtime link input
```

### G5. Synthetic applied result review_event_id linkage

Purpose:

- align generated analysis review outcome artifacts with future trace identity requirements;
- allow synthetic data to exercise `AnalysisAppliedResult.review_event_id` once runtime schema supports it.

Dependency:

```text
Runtime must first add AnalysisAppliedResult.review_event_id.
```

After that runtime migration lands, generator/importer work should:

- add `review_event_id` to `applied_results` artifacts;
- populate it from the review event generated in the same outcome case;
- update `analysis_artifact_importer` to import it;
- bump the applied result artifact schema version;
- bump `GENERATOR_VERSION` if generator output contract changes.

Do not infer historical links. Synthetic generation can produce future-valid data; it does not need to pretend older rows had explicit linkage.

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

## Proposed Order

```text
G1. map synthetic generator runtime authority gaps
G4. emit/import synthetic review runtime links
G3. mark synthetic validation logs as legacy bridge fixtures
G5. add review_event_id to synthetic applied result artifacts, after runtime linkage migration
G2. switch db seed importer from CSV paths to manifest JSONL artifacts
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

## Non-Goals

This plan does not:

- change generator code;
- change importer code;
- add new DB schema;
- remove CSV outputs;
- delete or rename `ValidationLog`;
- require JSONL-only imports immediately;
- add `review_event_id` before the runtime schema exists;
- make synthetic expected effects into governance authority.

## Success Criteria

This planning step is complete when the repo records that:

- generator JSONL emission is not enough while DB seed import still reads CSV;
- the first implementation priority is exercising direct review runtime links with synthetic data;
- `ValidationLog` generated rows are legacy bridge/projection fixtures, not authority;
- `review_event_id` in generated applied result artifacts depends on runtime schema support;
- JSONL import migration is important but should follow path-coverage work.
