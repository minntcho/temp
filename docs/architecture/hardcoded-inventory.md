# Hardcoded Inventory

## Purpose

This document tracks hardcoded values that currently shape the synthetic generator, review pipeline, and PCF calculation path.

The goal is not to remove every constant. The goal is to decide which values should stay as code constants, which values should become run profile parameters, and which values should be promoted into catalog, rule, or scenario data.

This matters most for the synthetic generator. If the generator keeps copying runtime hardcoded values, it remains a demo data producer. If those values are promoted into explicit catalogs, rules, profiles, and scenarios, the generator becomes a way to exercise the review system intentionally.

## Layer Taxonomy

| Layer | Use for | Examples |
|---|---|---|
| Code constant | Values that are structural and unlikely to vary by domain data | ID prefix format, artifact schema identifiers, deterministic rounding helper defaults |
| Profile parameter | Values that change by synthetic run or profile | reporting months, row counts, status distribution, DQR distribution, company mix, anomaly rates |
| Catalog data | Domain reference data that should be versioned and reused | material aliases, materials, emission factors, units, sites, suppliers, products |
| Rule config | Policy decisions that should be testable and explainable | allocation bans, outlier thresholds, proxy eligibility, review routing rules |
| Scenario config | Synthetic conditions designed to trigger review behavior | missing evidence, supplier ambiguity, site scope mismatch, unit error, proxy overuse |

## Generator Exchange Format Direction

The canonical generator exchange format is JSON-first.

New generator-facing catalogs, rules, profiles, scenarios, and small metadata files should use JSON by default. Large row-oriented generated artifacts should use JSONL, with one JSON object per line.

JSON is the target because it is readable with the Python standard library, keeps the generator independent from YAML or analytics-format dependencies, and can represent nested rule metadata without CSV column sprawl. JSONL is the target for generated rows because it stays streamable while preserving nested evidence, candidate, packet, and detector metadata.

Existing CSV artifacts may remain as compatibility or export surfaces until dedicated migration PRs change the generator, importers, and tests together. CSV should not define the future domain contract. The stable contract should be:

- `manifest.json`
- `artifact_id`
- `schema_version`
- JSON object shape
- artifact file path
- artifact format
- row count
- content hash

File extensions are storage renderers, not domain contracts. The manifest decides where an artifact is written, while the schema decides what it means.

CSV is allowed as a flat-table compatibility, bulk-import, or human-readable export renderer. It is not the canonical generator contract.

## Tool Boundary

The synthetic generator should remain usable as a standalone CLI tool. It should not require FastAPI, SQLAlchemy models, a live database, or imports from backend runtime services. It should not write directly to the runtime database.

The preferred dependency direction is:

1. generator reads JSON catalogs, rules, profiles, and scenarios,
2. generator writes a manifest plus JSON-first artifacts,
3. backend importers or projection adapters read those artifacts when runtime integration is needed,
4. runtime APIs read database state after import.

Runtime database state is authoritative only after an explicit importer has accepted the artifact bundle. This keeps the generator useful for local scenario work, fixture production, CI checks, and future non-Python consumers without turning it into a hidden subsystem of the application server.

## Artifact Contract Follow-Up

The next artifact contract document should lock down these decisions before runtime behavior moves:

- `schema_version` should exist at both the bundle manifest level and the individual artifact level.
- JSONL encoding should be canonical: UTF-8, deterministic key order, compact separators, one object per line, no blank lines, and a final newline.
- Importers should be idempotent. The first supported policy should be `replace_bundle`, scoped only to rows imported from the same synthetic bundle.
- The DB importer should record import batches with at least `bundle_id`, manifest hash, import policy, import status, import time, and row counts.
- Generated quantity normalization evidence should have room to become `artifacts/quantity_observations.jsonl`.
- Unit policy should have room to become `catalogs/unit_registry.json`, even if a later implementation uses a conversion engine.

## Inventory

| Location | Current hardcoded value | Problem | Layer | Move to | Priority | First action |
|---|---|---|---|---|---|---|
| `backend/services/pcf_service.py` | `MATERIAL_SYNONYMS` maps raw names such as `알루미늄`, `aluminum`, and `동박` to canonical names | Runtime normalization owns a small private material catalog, separate from review candidate matching | Catalog data | `catalogs/material_aliases.json` and `catalogs/materials.json` | P0 | Define shared material alias objects with `raw_alias`, `canonical_material_id`, `language_code`, `confidence`, and `source` |
| `backend/services/review_queue_service.py` | `MATERIAL_ALIASES` maps aliases to candidate JSON for review queue items | Review routing has its own material catalog shape that can drift from `PCFService` | Catalog data | `catalogs/material_aliases.json` plus an adapter that emits review candidates | P0 | Use one catalog source and keep the current candidate JSON as a projection, not the source |
| `backend/services/pcf_service.py` | `EMISSION_FACTOR_KR` with electricity factor `0.4500` | Factor value lacks effective period, factor ID, source version, and unit conversion boundary | Catalog data | `catalogs/emission_factors.json` | P0 | Add factor objects with `factor_id`, `region`, `activity_type`, `unit`, `co2e_factor`, `valid_from`, `valid_to`, `source`, `version` |
| `backend/services/governance_service.py` | Approval snapshot repeats `electricity_kr: 0.4500` | Approved audit snapshot can diverge from PCF calculation factor data | Catalog data | Same `catalogs/emission_factors.json`, captured into snapshot by factor ID/version | P0 | Make approval snapshot record the factor identity used by calculation, not a second literal |
| `backend/services/pcf_service.py` and `backend/services/ruledb_service.py` | `ECONOMIC` allocation is blocked with `ALLOC-001` and hardcoded Korean messages | The same rule exists in two services and cannot be generated against as rule data | Rule config | `rules/allocation_rules.json` | P0 | Move rule ID, field, operator, blocked value, severity, message, and expected action into rule data |
| `backend/services/pcf_service.py` | `lineRetentionTime / 24` | Calendar assumption is invisible and cannot vary by site, line, or shift pattern | Profile parameter, later catalog data | `profiles/factory_calendar.json` or profile-local `factory_calendar` | P1 | Introduce named `hours_per_day` in profile/config before site-specific calendars |
| `backend/database/models.py` | `workflow_status` default `DRAFT`, `dqr_level` default `High` | DB defaults are fine as fallbacks, but generator profiles need deliberate state variety | Profile parameter | `profiles/status_distribution.json` or profile-local distributions | P1 | Add profile fields for `workflow_status_distribution` and `dqr_distribution` |
| `backend/routes/pcf.py` | `target_status` defaults to `SUBMITTED`; lock states are `SUBMITTED` and `ACCEPTED`; failed normalization forces `RFI_REQUESTED` | Workflow policy is mixed into route logic and not directly reusable by scenario generation | Rule config | `rules/workflow_rules.json` | P1 | Document workflow transition rules before extracting runtime code |
| `backend/services/review_queue_service.py` | `NUMERIC_OUTLIER_THRESHOLD_MWH = 10000` and mock baseline message | Numeric review behavior is a single global threshold, while architecture expects company baseline and evaluation artifacts | Rule config, later profile parameter | `rules/review_routing_rules.json` and evaluation profile thresholds | P1 | Keep as smoke fallback, but mark anomaly-quality tests as `evaluation/` driven |
| `tools/synthetic_data/generator.py` | `activity_intensity()` maps activity type, size class, and company type to multipliers | Synthetic baseline physics are embedded in code, making profiles less expressive | Profile parameter | profile-local `activity_intensity_model` or `profiles/intensity_model.json` | P1 | Promote multiplier tables after material/factor/rule catalogs are stable |
| `tools/synthetic_data/generator.py` | `unit_for_activity()` maps `electricity`, `natural_gas`, `steam`, `diesel` to units | Unit catalog is duplicated conceptually with emission factors and input schemas | Catalog data | `catalogs/units.json` or `catalogs/activity_units.json` | P1 | Let emission factor objects carry expected unit first, then extract unit catalog if it grows |
| `tools/synthetic_data/generator.py` | `co2e_factor()` maps activity types to factors such as electricity `0.45` | Synthetic evaluation factors can drift from runtime PCF factors | Catalog data | `catalogs/emission_factors.json` | P0 | Use the same factor catalog for generator evaluation and PCF runtime fixtures |
| `tools/synthetic_data/generator.py` | Seed submission fallback `workflow_status=SUBMITTED`, `dqr_level=Medium` | Generator silently chooses state quality when profile cases omit values | Profile parameter | profile-local defaults and distributions | P1 | Make defaults explicit in profile metadata or fail when profile omits required state fields |
| `tools/synthetic_data/injection_analysis.py` | `AUTO_CLEAR`, `AUTO_WATCH`, `AUTO_SUSPECTED`, `AUTO_BLOCKED` map to scores and severity | Synthetic analysis score semantics are not inspectable or adjustable per detector version | Rule config | `rules/analysis_status_rules.json` | P1 | Move score and severity mapping behind detector policy version |
| `tools/synthetic_data/injection_analysis.py` | `DETECTOR_VERSION` and `PROXY_POLICY_VERSION` literals | Versions are recorded in metadata but are not tied to rule/config files | Rule config | Version fields in `rules/analysis_status_rules.json` and `rules/proxy_policy.json` | P1 | Record config file version and hash in `analysis_run_metadata.json` |
| `tools/synthetic_data/injection_analysis.py` | `proxy_value_for()` derives proxy values from company ID | Proxy behavior is deterministic but not grounded in baseline, peer group, or policy configuration | Rule config, scenario config | `rules/proxy_policy.json` and scenario expected effects | P1 | Replace formula with policy-driven fixture values after proxy catalog/rule shape is documented |
| `tools/synthetic_data/profiles/injections/monthly_variation.json` | Effects encode expected statuses and queue item types directly | This is acceptable for scenario config, but must remain an expected effect rather than operating truth | Scenario config | Keep in scenario files, validate against rule configs | P0 | Preserve `expected_effects.csv` as development expectation only |
| `frontend/src/components/dashboard/injectionWorkflowModel.ts` | UI carries large demo injection batches, status mappings, scores, and generated scenarios | Frontend demo data can drift from generator artifacts and backend analysis artifacts | Scenario config | Generated fixture artifact or shared sample JSON loaded by UI tests | P2 | Defer until backend generator catalogs stabilize |
| `frontend/src/components/dashboard/reviewQueueModel.ts` and `anomalyReviewModel.ts` | Demo review/anomaly rows and labels | Useful for empty UI states, but not an authority source for generator behavior | Scenario config | Keep as UI fallback, optionally mirror generated fixtures | P2 | Add comments or metadata marking these as display-only fallbacks |

## Priority Order

1. JSON-first artifact contract, JSONL canonical rows, and standalone generator boundary.
2. Material aliases and material catalog.
3. Emission factors, including region, unit, validity period, source, and version.
4. Allocation and workflow rules.
5. Workflow and DQR profile distributions.
6. Plant, line, calendar, and activity intensity assumptions.
7. Analysis status, proxy policy, and detector policy version configs.
8. Frontend demo fixture alignment.

## Extraction Principles

- The generator may create source rows, expected effects, and fixture projections. It must not become the authority for governance decisions.
- `expected_effects.csv` and `source_trace/*.csv` are development evaluation aids, not operating truth.
- New extracted catalogs, rules, profiles, and scenarios should be JSON files unless a later PR explicitly changes the storage contract.
- New large generated artifacts should be JSONL files unless the artifact contract explicitly allows another canonical renderer.
- Catalog data should be reusable by runtime services and generator code. If a runtime service and generator need the same value, the value belongs in a catalog or rule file.
- Profile values should be run-specific. If a value changes because the synthetic world changes, keep it in the profile.
- Rule configs should carry human-readable messages and expected actions because those are part of review explainability.
- Backend importers and projection adapters should integrate generator artifacts with runtime services. The generator itself should not import backend runtime modules.
- Runtime APIs should ultimately read database authority, not generator files, after an artifact bundle has been imported.
- Code constants should be boring and structural. If a domain expert would change it, it probably does not belong as a code constant.

## Next PR Boundary

The next cleanup PR should be docs-first:

1. Keep this inventory as the source checklist.
2. Add a generator artifact contract for `manifest.json`, JSONL artifact entries, hash rules, CSV export rules, and importer responsibilities.
3. Add target JSON contracts for `catalogs/material_aliases.json`, `catalogs/emission_factors.json`, `catalogs/unit_registry.json`, and `rules/allocation_rules.json`.
4. Do not move runtime behavior yet.

The next implementation PR can then add JSON manifest and JSONL IO helpers before extracting material aliases. That keeps the generator contract stable before shared catalog data starts depending on it.

## Relation To X Resolution

X Resolution should consume system-built packets and human governance decisions. The generator should only create conditions that produce X Resolution work, such as material no-candidate, supplier ambiguity, site scope mismatch, unit conflict, or factor-period mismatch.

That means future generator scenarios should describe:

- the raw source row,
- the candidate catalog/rule evidence,
- the expected review task type,
- the expected packet inputs,
- and the expected human action category.

They should not pre-authorize the final governance ID.
