# Generator Artifact Contract

## Purpose

This document defines the exchange contract between the synthetic data generator and downstream importers, projections, tests, and runtime services.

The generator creates artifact bundles. It does not write the runtime database and it does not become the authority for governance decisions. Runtime database state becomes authoritative only after an explicit importer validates and imports a bundle.

This document is the format and handoff layer above the existing synthetic documents:

- `synthetic-db-seed-contract.md` defines the current DB seed shape.
- `anomaly-dataset-contract.md` defines evaluation artifacts for anomaly detection.
- `injection-batch-pipeline.md` defines repeated batch injection flow.
- `analysis-run-pipeline.md` defines analysis, review, applied result, and comparison artifacts.
- `hardcoded-inventory.md` tracks values that should move into catalogs, rules, profiles, and scenarios.

Those documents currently show many CSV examples because the first generator implementation writes CSV artifacts. For new work, CSV is a compatibility/export renderer. The canonical generator exchange contract is JSON-first, with JSONL for large row-oriented artifacts.

## Design Decision

The stable contract is:

```text
manifest.json
artifact_id
schema_version
artifact path
artifact format
row count
content hash
record schema
```

File extension is not the domain contract. The manifest maps an artifact ID to a concrete file path and renderer. The schema version defines what the records mean.

The default renderers are:

| Renderer | Use for | Authority |
|---|---|---|
| JSON | manifests, catalogs, rules, profiles, scenarios, small metadata | canonical |
| JSONL | generated row/event/packet artifacts | canonical |
| CSV | flat-table export, compatibility, bulk-import bridge | non-canonical unless a legacy importer explicitly consumes it |

JSON is preferred because the generator can read and write it with the Python standard library. JSONL is preferred for generated datasets because it is streamable and still preserves nested evidence, candidate, detector, and packet metadata.

## Authority Boundary

| Layer | Authority |
|---|---|
| Generator | Owns deterministic scenario expansion and artifact writing |
| Artifact bundle | Owns exchange metadata, row counts, hashes, and schema versions |
| Importer | Owns validation, idempotency, DB mapping, and import audit |
| Runtime database | Owns application state after import |
| Runtime API | Reads DB-backed state after import |
| CSV export | Human-readable or compatibility view, not source of truth |

The generator must remain a standalone CLI/tooling layer. It must not import `backend`, FastAPI, SQLAlchemy, or runtime database models. It must not require a live database.

The importer is the bridge. It may know both the artifact contract and the runtime DB model. That dependency direction keeps the generator portable and keeps DB authority explicit.

## Bundle Layout

The recommended bundle layout is:

```text
out/synthetic_runs/<bundle_id>/
  manifest.json
  generation_report.json
  catalogs/
    material_aliases.json
    emission_factors.json
    unit_registry.json
  rules/
    allocation_rules.json
    analysis_status_rules.json
    proxy_policy.json
  profiles/
    run_profile.json
  scenarios/
    injection_scenario.json
  artifacts/
    db_seed/
      companies.jsonl
      sites.jsonl
      products.jsonl
      submissions.jsonl
      activity_data.jsonl
      validation_logs.jsonl
    source_trace/
      source_to_seed_map.jsonl
    evaluation/
      company_profiles.jsonl
      monthly_baseline.jsonl
      monthly_observed.jsonl
      anomaly_events.jsonl
      anomaly_candidates.jsonl
      baseline_confidence.jsonl
      review_seed_cases.jsonl
      source_to_observation_map.jsonl
    injections/
      injection_batches.jsonl
      submitted_rows.jsonl
      expected_effects.jsonl
      source_trace.jsonl
    normalization/
      quantity_observations.jsonl
    analysis/
      analysis_runs.jsonl
      initial_analysis_results.jsonl
      review_queue_items.jsonl
      review_events.jsonl
      applied_results.jsonl
      analysis_comparison.jsonl
    review_context/
      submission_analysis_queue_links.jsonl
    comparisons/
      emission_series_initial.jsonl
      emission_series_applied.jsonl
      emission_delta_reasons.jsonl
  exports/
    db_seed/
      submissions.csv
      activity_data.csv
    analysis/
      review_queue_items.csv
    review_context/
      submission_analysis_queue_links.csv
```

The layout is recommended, not authoritative by itself. `manifest.json` is the authority for which artifacts exist, where they are stored, and which schema version they use.

## Manifest Contract

`manifest.json` describes one generated bundle.

Minimum shape:

```json
{
  "manifest_version": "1.0",
  "bundle_id": "synthetic-run-20260601-001",
  "generator": "rkbuhtig_synthetic_db_seed",
  "generator_version": "0.1.0",
  "created_at": "2026-06-01T00:00:00Z",
  "profile": {
    "profile_id": "anomaly_mvp_v1",
    "schema_version": "1.0",
    "random_seed": 42
  },
  "import_policy": "replace_bundle",
  "artifacts": [
    {
      "artifact_id": "submissions",
      "schema_version": "1.0",
      "path": "artifacts/db_seed/submissions.jsonl",
      "format": "jsonl",
      "role": "db_seed",
      "row_count": 6,
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "import_target": "submissions",
      "depends_on": ["companies", "sites", "products"]
    }
  ],
  "exports": [
    {
      "export_id": "submissions_csv",
      "source_artifact_id": "submissions",
      "path": "exports/db_seed/submissions.csv",
      "format": "csv",
      "row_count": 6,
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    }
  ]
}
```

Rules:

- `manifest_version` versions the manifest shape.
- `bundle_id` identifies the generated bundle and is the idempotency key for imports.
- Each artifact has its own `schema_version` because artifacts can evolve independently.
- `artifacts` lists canonical inputs to importers, projections, or evaluation tools.
- `exports` lists derived compatibility views.
- The manifest hash is computed over the `manifest.json` file bytes as written.
- Artifact hashes are computed over the artifact file bytes as written.
- A manifest does not include its own manifest hash. Importers record that hash in their import audit state.

## Artifact Entry Contract

Each artifact entry must include:

| Field | Meaning |
|---|---|
| `artifact_id` | Stable logical name such as `review_queue_items` |
| `schema_version` | Record schema version for this artifact |
| `path` | Path relative to the bundle root |
| `format` | `json`, `jsonl`, or `csv` |
| `role` | Logical role such as `db_seed`, `evaluation`, `analysis`, `review_context`, `catalog`, or `rule` |
| `row_count` | Number of records for row-oriented artifacts |
| `sha256` | Content hash of the artifact bytes |

Recommended fields:

| Field | Meaning |
|---|---|
| `import_target` | Runtime DB table or importer target, when importable |
| `depends_on` | Artifact IDs that must be imported first |
| `source_artifact_id` | Canonical artifact used to derive this artifact |
| `batch_id` | Injection batch ID when the artifact is batch-scoped |

An artifact ID should be stable even if the file path changes. For example, `review_queue_items` can move from `analysis/review_queue_items.csv` to `artifacts/analysis/review_queue_items.jsonl` without changing its logical identity.

## JSONL Rules

Canonical JSONL files must follow these rules:

- UTF-8 encoding.
- No byte order mark.
- One JSON object per line.
- No blank lines.
- Final newline required.
- Deterministic key order.
- Compact separators.
- `null` for missing values, not empty strings.
- Nested objects and arrays are allowed.

The writer should produce each line with semantics equivalent to:

```python
json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
```

The final file hash must be computed from the exact bytes that the writer emits.

## Record Contract

Each JSONL record should carry a stable primary identifier using the native domain field for that artifact:

| Artifact | Primary identifier |
|---|---|
| `companies` | `company_id` |
| `sites` | `site_id` |
| `products` | `product_id` |
| `submissions` | `sub_id` |
| `activity_data` | `act_id` |
| `validation_logs` | `log_id` |
| `monthly_observed` | `observation_id` |
| `anomaly_events` | `anomaly_event_id` |
| `anomaly_candidates` | `candidate_id` |
| `injection_batches` | `batch_id` |
| `submitted_rows` | `source_row_id` |
| `analysis_runs` | `analysis_run_id` |
| `initial_analysis_results` | `initial_result_id` |
| `review_queue_items` | `queue_item_id` |
| `submission_analysis_queue_links` | Natural key: `sub_id`, `synthetic_bundle_id`, `analysis_run_id`, `queue_item_id` |
| `review_events` | `review_event_id` |
| `applied_results` | `applied_id` |
| `quantity_observations` | `quantity_id` |

Records may include `bundle_id` when that makes debugging or safe import easier. Importers should not rely on that field alone. Import audit state must still record which DB rows came from which bundle.

Timestamps should use ISO 8601 strings. Reporting months should use `YYYY-MM`.

## Review Context Link Artifacts

`review_context` artifacts connect submitted seed rows to imported analysis runtime rows. They are not `db_seed` artifacts because they depend on both seed records and analysis artifacts already being present.

The current link artifact is `submission_analysis_queue_links`. Its JSONL rows omit DB-owned `link_id`; importers persist links through the natural key `sub_id`, `synthetic_bundle_id`, `analysis_run_id`, and `queue_item_id`.

Required dependencies:

```text
submissions
activity_data
analysis_runs
initial_analysis_results
review_queue_items
```

The compatibility CSV renderer may exist for inspection and parity tests, but the manifest-declared JSONL artifact is the canonical exchange record.

## Quantity Observations

`quantity_observations` is reserved for unit and normalization evidence. It prevents unit-review behavior from being buried inside unrelated activity or analysis records.

Example:

```json
{
  "quantity_id": "QTY-202606-0001",
  "activity_id": "ACT-9203",
  "field_name": "total_power",
  "raw_value": 0.5,
  "raw_unit": "MWh",
  "expected_dimension": "energy",
  "canonical_value": 500,
  "canonical_unit": "kWh",
  "normalization_status": "AUTO_APPLIED",
  "issue_code": null
}
```

This artifact is not required for the first JSONL IO implementation, but the contract reserves it so later unit normalization, anomaly detection, and X Resolution packets can share the same evidence.

## Catalog And Rule Files

Generator-facing catalogs and rules should be JSON files.

Initial files:

```text
catalogs/material_aliases.json
catalogs/materials.json
catalogs/emission_factors.json
catalogs/unit_registry.json
rules/allocation_rules.json
rules/analysis_status_rules.json
rules/proxy_policy.json
profiles/run_profile.json
scenarios/injection_scenario.json
```

Catalogs and rules should include their own `schema_version`. If a runtime service and the generator need the same domain value, that value belongs in a catalog or rule file instead of being copied into code.

`unit_registry.json` describes accepted domain units and aliases. A conversion engine may still be used later, but the registry is the project-specific contract for which dimensions and aliases are accepted.

## CSV Export Rules

CSV exports are derived views. They exist for compatibility, inspection, or bulk-loading workflows that are still CSV-backed.

Rules:

- CSV exports should be generated from canonical JSONL artifacts.
- CSV exports should appear under `exports/`.
- CSV exports must reference `source_artifact_id` in `manifest.json`.
- CSV headers should remain stable for compatibility tests.
- Nested JSON values may be rendered as compact JSON strings, but that flattening is not canonical.
- Empty string conversion is a renderer concern. Canonical JSONL uses `null`.

Current CSV contracts in older docs remain valid for existing code until the generator, importer, and tests migrate together. New canonical contracts should be JSON/JSONL.

During the legacy CSV-helper transition, generated manifests may list existing role-directory CSV files such as `db_seed/submissions.csv` under `exports` while keeping their current paths. Moving those CSV renderers under `exports/` is a separate compatibility-preserving slice.

## Importer Responsibilities

The DB importer must:

1. Read `manifest.json`.
2. Validate `manifest_version`.
3. Validate each required artifact entry.
4. Verify artifact hashes.
5. Verify row counts.
6. Validate supported `schema_version` values.
7. Import artifacts in dependency order.
8. Apply the declared import policy.
9. Record import audit state.
10. Commit the import as one logical operation.

The first supported import policy should be:

```text
replace_bundle
```

For `replace_bundle`, importing the same `bundle_id` replaces rows previously imported from that bundle. The replacement scope must be limited to rows recorded as belonging to that synthetic bundle. The importer must not delete unrelated runtime, manual, or production-like data.

Import audit state should include at least:

```text
synthetic_import_batches
- bundle_id
- manifest_hash
- import_policy
- import_status
- imported_at
- row_counts
- error_summary
```

If the existing DB schema cannot yet store bundle linkage on every imported row, the importer should maintain enough import audit detail to identify which rows it created or replaced.

## Runtime Boundary

After import, runtime APIs should read database authority, not generator files.

Generator files can remain useful for:

- local fixture generation,
- CI checks,
- importer tests,
- demo reset flows,
- CSV export parity tests,
- audit comparison between generated expectation and imported state.

They should not be read by normal runtime routes once the corresponding DB-backed service exists.

## Relationship To X Resolution

X Resolution consumes system-built packets and human governance decisions. Generator artifacts may create the conditions that produce X Resolution work, such as:

- material no-candidate,
- supplier ambiguity,
- site scope mismatch,
- unit conflict,
- factor-period mismatch,
- proxy overuse,
- unexplained anomaly.

Generator artifacts may include expected task types and packet inputs for testing. They must not pre-authorize the final governance ID or human decision.

## Migration Slices

Recommended implementation order:

1. Add JSON manifest and JSONL IO helpers under `tools/synthetic_data`.
2. Add schema registry checks for artifact IDs and schema versions.
3. Add backend import ban tests for `tools/synthetic_data`.
4. Emit canonical JSONL artifacts while preserving existing CSV outputs.
5. Move CSV files under `exports/` as derived renderers.
6. Add JSON catalogs and rules for material aliases, emission factors, units, and allocation.
7. Add a DB importer that validates manifest, hashes, row counts, and `replace_bundle` scope.
8. Move analysis runtime reads from artifact files to DB-backed services.

Each slice should keep existing tests passing or update them in the same PR that changes the contract they assert.

## Non-Goals

This contract does not:

- require rewriting the current CSV generator in one PR,
- make CSV the future source of truth,
- add YAML as a dependency,
- require Parquet or analytics storage formats,
- allow the generator to import backend runtime modules,
- allow the generator to write directly to the runtime DB,
- make expected effects into governance authority,
- make runtime APIs read JSONL after DB import.
