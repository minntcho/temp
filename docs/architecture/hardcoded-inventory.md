# Hardcoded Inventory

## Purpose

This document tracks hardcoded values that currently shape the synthetic generator, review pipeline, and PCF calculation path.

The goal is not to remove every constant. The goal is to decide which values should stay as code constants, which values should become run profile parameters, and which values should be promoted into catalog, rule, or scenario data.

This matters most for the synthetic generator. If the generator keeps copying runtime hardcoded values, it remains a demo data producer. If those values are promoted into explicit catalogs, rules, profiles, and scenarios, the generator becomes a way to exercise the review system intentionally.

## Layer Taxonomy

| Layer | Use for | Examples |
|---|---|---|
| Code constant | Values that are structural and unlikely to vary by domain data | ID prefix format, CSV header order, deterministic rounding helper defaults |
| Profile parameter | Values that change by synthetic run or profile | reporting months, row counts, status distribution, DQR distribution, company mix, anomaly rates |
| Catalog data | Domain reference data that should be versioned and reused | material aliases, materials, emission factors, units, sites, suppliers, products |
| Rule config | Policy decisions that should be testable and explainable | allocation bans, outlier thresholds, proxy eligibility, review routing rules |
| Scenario config | Synthetic conditions designed to trigger review behavior | missing evidence, supplier ambiguity, site scope mismatch, unit error, proxy overuse |

## Inventory

| Location | Current hardcoded value | Problem | Layer | Move to | Priority | First action |
|---|---|---|---|---|---|---|
| `backend/services/pcf_service.py` | `MATERIAL_SYNONYMS` maps raw names such as `알루미늄`, `aluminum`, and `동박` to canonical names | Runtime normalization owns a small private material catalog, separate from review candidate matching | Catalog data | `catalogs/material_aliases.yaml` and `catalogs/materials.csv` | P0 | Define shared material alias rows with `raw_alias`, `canonical_material_id`, `language_code`, `confidence`, and `source` |
| `backend/services/review_queue_service.py` | `MATERIAL_ALIASES` maps aliases to candidate JSON for review queue items | Review routing has its own material catalog shape that can drift from `PCFService` | Catalog data | `catalogs/material_aliases.yaml` plus an adapter that emits review candidates | P0 | Use one catalog source and keep the current candidate JSON as a projection, not the source |
| `backend/services/pcf_service.py` | `EMISSION_FACTOR_KR` with electricity factor `0.4500` | Factor value lacks effective period, factor ID, source version, and unit conversion boundary | Catalog data | `catalogs/emission_factors.csv` | P0 | Add factor rows with `factor_id`, `region`, `activity_type`, `unit`, `co2e_factor`, `valid_from`, `valid_to`, `source`, `version` |
| `backend/services/governance_service.py` | Approval snapshot repeats `electricity_kr: 0.4500` | Approved audit snapshot can diverge from PCF calculation factor data | Catalog data | Same `catalogs/emission_factors.csv`, captured into snapshot by factor ID/version | P0 | Make approval snapshot record the factor identity used by calculation, not a second literal |
| `backend/services/pcf_service.py` and `backend/services/ruledb_service.py` | `ECONOMIC` allocation is blocked with `ALLOC-001` and hardcoded Korean messages | The same rule exists in two services and cannot be generated against as rule data | Rule config | `rules/allocation_rules.yaml` | P0 | Move rule ID, field, operator, blocked value, severity, message, and expected action into rule data |
| `backend/services/pcf_service.py` | `lineRetentionTime / 24` | Calendar assumption is invisible and cannot vary by site, line, or shift pattern | Profile parameter, later catalog data | `profiles/factory_calendar.yaml` or profile-local `factory_calendar` | P1 | Introduce named `hours_per_day` in profile/config before site-specific calendars |
| `backend/database/models.py` | `workflow_status` default `DRAFT`, `dqr_level` default `High` | DB defaults are fine as fallbacks, but generator profiles need deliberate state variety | Profile parameter | `profiles/status_distribution.yaml` or profile-local distributions | P1 | Add profile fields for `workflow_status_distribution` and `dqr_distribution` |
| `backend/routes/pcf.py` | `target_status` defaults to `SUBMITTED`; lock states are `SUBMITTED` and `ACCEPTED`; failed normalization forces `RFI_REQUESTED` | Workflow policy is mixed into route logic and not directly reusable by scenario generation | Rule config | `rules/workflow_rules.yaml` | P1 | Document workflow transition rules before extracting runtime code |
| `backend/services/review_queue_service.py` | `NUMERIC_OUTLIER_THRESHOLD_MWH = 10000` and mock baseline message | Numeric review behavior is a single global threshold, while architecture expects company baseline and evaluation artifacts | Rule config, later profile parameter | `rules/review_routing_rules.yaml` and evaluation profile thresholds | P1 | Keep as smoke fallback, but mark anomaly-quality tests as `evaluation/` driven |
| `tools/synthetic_data/generator.py` | `activity_intensity()` maps activity type, size class, and company type to multipliers | Synthetic baseline physics are embedded in code, making profiles less expressive | Profile parameter | profile-local `activity_intensity_model` or `profiles/intensity_model.yaml` | P1 | Promote multiplier tables after material/factor/rule catalogs are stable |
| `tools/synthetic_data/generator.py` | `unit_for_activity()` maps `electricity`, `natural_gas`, `steam`, `diesel` to units | Unit catalog is duplicated conceptually with emission factors and input schemas | Catalog data | `catalogs/units.csv` or `catalogs/activity_units.yaml` | P1 | Let emission factor rows carry expected unit first, then extract unit catalog if it grows |
| `tools/synthetic_data/generator.py` | `co2e_factor()` maps activity types to factors such as electricity `0.45` | Synthetic evaluation factors can drift from runtime PCF factors | Catalog data | `catalogs/emission_factors.csv` | P0 | Use the same factor catalog for generator evaluation and PCF runtime fixtures |
| `tools/synthetic_data/generator.py` | Seed submission fallback `workflow_status=SUBMITTED`, `dqr_level=Medium` | Generator silently chooses state quality when profile cases omit values | Profile parameter | profile-local defaults and distributions | P1 | Make defaults explicit in profile metadata or fail when profile omits required state fields |
| `tools/synthetic_data/injection_analysis.py` | `AUTO_CLEAR`, `AUTO_WATCH`, `AUTO_SUSPECTED`, `AUTO_BLOCKED` map to scores and severity | Synthetic analysis score semantics are not inspectable or adjustable per detector version | Rule config | `rules/analysis_status_rules.yaml` | P1 | Move score and severity mapping behind detector policy version |
| `tools/synthetic_data/injection_analysis.py` | `DETECTOR_VERSION` and `PROXY_POLICY_VERSION` literals | Versions are recorded in metadata but are not tied to rule/config files | Rule config | Version fields in `rules/analysis_status_rules.yaml` and `rules/proxy_policy.yaml` | P1 | Record config file version and hash in `analysis_run_metadata.json` |
| `tools/synthetic_data/injection_analysis.py` | `proxy_value_for()` derives proxy values from company ID | Proxy behavior is deterministic but not grounded in baseline, peer group, or policy configuration | Rule config, scenario config | `rules/proxy_policy.yaml` and scenario expected effects | P1 | Replace formula with policy-driven fixture values after proxy catalog/rule shape is documented |
| `tools/synthetic_data/profiles/injections/monthly_variation.json` | Effects encode expected statuses and queue item types directly | This is acceptable for scenario config, but must remain an expected effect rather than operating truth | Scenario config | Keep in scenario files, validate against rule configs | P0 | Preserve `expected_effects.csv` as development expectation only |
| `frontend/src/components/dashboard/injectionWorkflowModel.ts` | UI carries large demo injection batches, status mappings, scores, and generated scenarios | Frontend demo data can drift from generator artifacts and backend analysis artifacts | Scenario config | Generated fixture artifact or shared sample JSON loaded by UI tests | P2 | Defer until backend generator catalogs stabilize |
| `frontend/src/components/dashboard/reviewQueueModel.ts` and `anomalyReviewModel.ts` | Demo review/anomaly rows and labels | Useful for empty UI states, but not an authority source for generator behavior | Scenario config | Keep as UI fallback, optionally mirror generated fixtures | P2 | Add comments or metadata marking these as display-only fallbacks |

## Priority Order

1. Material aliases and material catalog.
2. Emission factors, including region, unit, validity period, source, and version.
3. Allocation and workflow rules.
4. Workflow and DQR profile distributions.
5. Plant, line, calendar, and activity intensity assumptions.
6. Analysis status, proxy policy, and detector policy version configs.
7. Frontend demo fixture alignment.

## Extraction Principles

- The generator may create source rows, expected effects, and fixture projections. It must not become the authority for governance decisions.
- `expected_effects.csv` and `source_trace/*.csv` are development evaluation aids, not operating truth.
- Catalog data should be reusable by runtime services and generator code. If a runtime service and generator need the same value, the value belongs in a catalog or rule file.
- Profile values should be run-specific. If a value changes because the synthetic world changes, keep it in the profile.
- Rule configs should carry human-readable messages and expected actions because those are part of review explainability.
- Code constants should be boring and structural. If a domain expert would change it, it probably does not belong as a code constant.

## First PR Boundary

The first cleanup PR should be docs-first:

1. Keep this inventory as the source checklist.
2. Add target file contracts for `catalogs/material_aliases.yaml`, `catalogs/emission_factors.csv`, and `rules/allocation_rules.yaml`.
3. Do not move runtime behavior yet.

The next implementation PR can then extract material aliases first, because that gives both the generator and review queue a shared domain catalog without changing the authority model.

## Relation To X Resolution

X Resolution should consume system-built packets and human governance decisions. The generator should only create conditions that produce X Resolution work, such as material no-candidate, supplier ambiguity, site scope mismatch, unit conflict, or factor-period mismatch.

That means future generator scenarios should describe:

- the raw source row,
- the candidate catalog/rule evidence,
- the expected review task type,
- the expected packet inputs,
- and the expected human action category.

They should not pre-authorize the final governance ID.
