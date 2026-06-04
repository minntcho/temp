from __future__ import annotations

import csv
import hashlib
import math
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .anomaly_candidates import build_anomaly_candidate_rows
from .artifact_manifest import ArtifactEntry, ExportEntry
from .jsonl_io import write_jsonl
from .review_transition_rules import load_review_transition_rules
from .schema import (
    ANALYSIS_HEADERS,
    ANALYSIS_OPTIONAL_HEADERS,
    DB_SEED_HEADERS,
    EVALUATION_HEADERS,
    REVIEW_CONTEXT_HEADERS,
    SOURCE_TRACE_HEADERS,
)

GENERATOR_NAME = "rkbuhtig_synthetic_db_seed"
GENERATOR_VERSION = "0.1.0"
PROFILE_DIR = Path(__file__).parent / "profiles"


@dataclass(frozen=True)
class GenerationResult:
    run_id: str
    out_dir: Path
    record_counts: dict[str, int]


def generate_db_seed_run(
    *,
    out_dir: Path,
    seed: int,
    profile_name: str = "review_smoke",
    profile_path: Path | None = None,
) -> GenerationResult:
    profile = load_profile(profile_name=profile_name, profile_path=profile_path)
    run_id = out_dir.name
    db_seed_dir = out_dir / "exports" / "db_seed"
    trace_dir = out_dir / "exports" / "source_trace"
    db_seed_dir.mkdir(parents=True, exist_ok=True)
    trace_dir.mkdir(parents=True, exist_ok=True)

    rows = build_seed_rows(profile=profile, seed=seed, run_id=run_id)
    record_counts: dict[str, int] = {}
    artifact_entries: list[ArtifactEntry] = []
    export_entries: list[ExportEntry] = []
    for file_name, headers in DB_SEED_HEADERS.items():
        csv_path = db_seed_dir / file_name
        record_counts[f"exports/db_seed/{file_name}"] = write_csv(csv_path, headers, rows[file_name])
        export_entries.append(
            write_csv_export_entry(out_dir=out_dir, file_name=file_name, path=csv_path)
        )
        artifact_entries.append(
            write_artifact_jsonl(
                out_dir=out_dir,
                role="db_seed",
                file_name=file_name,
                headers=headers,
                rows=rows[file_name],
                record_counts=record_counts,
            )
        )
    for file_name, headers in SOURCE_TRACE_HEADERS.items():
        csv_path = trace_dir / file_name
        record_counts[f"exports/source_trace/{file_name}"] = write_csv(csv_path, headers, rows[file_name])
        export_entries.append(write_csv_export_entry(out_dir=out_dir, file_name=file_name, path=csv_path))
        artifact_entries.append(
            write_artifact_jsonl(
                out_dir=out_dir,
                role="source_trace",
                file_name=file_name,
                headers=headers,
                rows=rows[file_name],
                record_counts=record_counts,
            )
        )

    output_contract = ["db_seed", "source_trace"]
    if profile.get("evaluation"):
        output_contract.append("evaluation")
        evaluation_dir = out_dir / "exports" / "evaluation"
        evaluation_dir.mkdir(parents=True, exist_ok=True)
        evaluation_rows = build_evaluation_rows(profile=profile, seed=seed, run_id=run_id)
        for file_name, headers in EVALUATION_HEADERS.items():
            csv_path = evaluation_dir / file_name
            record_counts[f"exports/evaluation/{file_name}"] = write_csv(
                csv_path,
                headers,
                evaluation_rows[file_name],
            )
            export_entries.append(write_csv_export_entry(out_dir=out_dir, file_name=file_name, path=csv_path))
            artifact_entries.append(
                write_artifact_jsonl(
                    out_dir=out_dir,
                    role="evaluation",
                    file_name=file_name,
                    headers=headers,
                    rows=evaluation_rows[file_name],
                    record_counts=record_counts,
                )
            )
        output_contract.append("analysis")
        analysis_dir = out_dir / "exports" / "analysis"
        analysis_dir.mkdir(parents=True, exist_ok=True)
        analysis_rows = build_analysis_rows(profile=profile, run_id=run_id, evaluation_rows=evaluation_rows)
        for file_name, headers in ANALYSIS_HEADERS.items():
            csv_path = analysis_dir / file_name
            record_counts[f"exports/analysis/{file_name}"] = write_csv(
                csv_path,
                headers,
                analysis_rows[file_name],
            )
            export_entries.append(write_csv_export_entry(out_dir=out_dir, file_name=file_name, path=csv_path))
            artifact_entries.append(
                write_artifact_jsonl(
                    out_dir=out_dir,
                    role="analysis",
                    file_name=file_name,
                    headers=headers,
                    rows=analysis_rows[file_name],
                    record_counts=record_counts,
                )
            )
        optional_analysis_rows = build_analysis_review_outcome_rows(profile=profile, analysis_rows=analysis_rows)
        for file_name, optional_rows in optional_analysis_rows.items():
            artifact_entries.append(
                write_artifact_jsonl(
                    out_dir=out_dir,
                    role="analysis",
                    file_name=file_name,
                    headers=ANALYSIS_OPTIONAL_HEADERS[file_name],
                    rows=optional_rows,
                    record_counts=record_counts,
                )
            )
        review_context_rows = build_review_context_rows(
            run_id=run_id,
            seed_rows=rows,
            evaluation_rows=evaluation_rows,
            analysis_rows=analysis_rows,
        )
        if review_context_rows["submission_analysis_queue_links.csv"]:
            output_contract.append("review_context")
            review_context_dir = out_dir / "exports" / "review_context"
            review_context_dir.mkdir(parents=True, exist_ok=True)
            for file_name, headers in REVIEW_CONTEXT_HEADERS.items():
                link_rows = review_context_rows[file_name]
                csv_path = review_context_dir / file_name
                record_counts[f"exports/review_context/{file_name}"] = write_csv(
                    csv_path,
                    headers,
                    link_rows,
                )
                export_entries.append(
                    write_csv_export_entry(out_dir=out_dir, file_name=file_name, path=csv_path)
                )
                artifact_entries.append(
                    write_artifact_jsonl(
                        out_dir=out_dir,
                        role="review_context",
                        file_name=file_name,
                        headers=headers,
                        rows=link_rows,
                        record_counts=record_counts,
                    )
                )

    manifest = {
        "manifest_version": "1.0",
        "bundle_id": run_id,
        "generator": GENERATOR_NAME,
        "generator_version": GENERATOR_VERSION,
        "phase": "db_seed_contract_v1",
        "seed": seed,
        "run_id": run_id,
        "profile": profile["profile_name"],
        "import_policy": "replace_bundle",
        "output_contract": output_contract,
        "artifacts": [entry.to_dict() for entry in artifact_entries],
        "exports": [entry.to_dict() for entry in export_entries],
        "db_seed_files": list(DB_SEED_HEADERS),
        "source_trace_files": list(SOURCE_TRACE_HEADERS),
        "notes": "Synthetic files match this repo's seed/import contract; they do not write to the database.",
    }
    if profile.get("evaluation"):
        manifest["evaluation_files"] = list(EVALUATION_HEADERS)
        manifest["analysis_files"] = list(ANALYSIS_HEADERS)
    if "review_context" in output_contract:
        manifest["review_context_files"] = list(REVIEW_CONTEXT_HEADERS)

    report = {
        "status": "created",
        "phase": "db_seed_contract_v1",
        "run_id": run_id,
        "profile": profile["profile_name"],
        "scenario_count": len(profile["cases"]),
        "record_counts": record_counts,
        "expected_decisions": sorted({case["decision"] for case in profile["cases"]}),
    }

    write_json(out_dir / "manifest.json", manifest)
    write_json(out_dir / "generation_report.json", report)
    return GenerationResult(run_id=run_id, out_dir=out_dir, record_counts=record_counts)


def write_artifact_jsonl(
    *,
    out_dir: Path,
    role: str,
    file_name: str,
    headers: list[str],
    rows: list[dict[str, Any]],
    record_counts: dict[str, int],
) -> ArtifactEntry:
    artifact_id = artifact_id_for_file(file_name)
    path = out_dir / "artifacts" / role / f"{artifact_id}.jsonl"
    jsonl_rows = [project_jsonl_row(row=row, headers=headers) for row in rows]
    stats = write_jsonl(path, jsonl_rows)
    record_counts[f"artifacts/{role}/{artifact_id}.jsonl"] = stats.row_count
    return ArtifactEntry.from_file(
        artifact_id=artifact_id,
        schema_version="1.0",
        bundle_root=out_dir,
        path=path,
        role=role,
        import_target=import_target_for(artifact_id, role),
        depends_on=dependencies_for(artifact_id),
    )


def write_csv_export_entry(*, out_dir: Path, file_name: str, path: Path) -> ExportEntry:
    artifact_id = artifact_id_for_file(file_name)
    return ExportEntry.from_file(
        export_id=f"{artifact_id}_csv",
        source_artifact_id=artifact_id,
        bundle_root=out_dir,
        path=path,
    )


def artifact_id_for_file(file_name: str) -> str:
    return Path(file_name).stem


def project_jsonl_row(*, row: dict[str, Any], headers: list[str]) -> dict[str, Any]:
    return {header: canonical_jsonl_value(row.get(header, "")) for header in headers}


def canonical_jsonl_value(value: Any) -> Any:
    if value == "":
        return None
    if value == "true":
        return True
    if value == "false":
        return False
    return value


def import_target_for(artifact_id: str, role: str) -> str | None:
    if role == "db_seed":
        return artifact_id
    if role == "analysis":
        return {
            "review_events": "analysis_review_events",
            "applied_results": "analysis_applied_results",
        }.get(artifact_id)
    if role == "review_context":
        return {
            "submission_analysis_queue_links": "submission_analysis_queue_links",
        }.get(artifact_id)
    return None


def dependencies_for(artifact_id: str) -> list[str]:
    dependencies = {
        "sites": ["companies"],
        "products": ["companies"],
        "submissions": ["companies", "sites", "products"],
        "activity_data": ["submissions"],
        "validation_logs": ["submissions"],
        "review_events": ["analysis_runs", "review_queue_items"],
        "applied_results": [
            "analysis_runs",
            "review_queue_items",
            "initial_analysis_results",
            "review_events",
        ],
        "submission_analysis_queue_links": [
            "submissions",
            "activity_data",
            "analysis_runs",
            "initial_analysis_results",
            "review_queue_items",
        ],
    }
    return dependencies.get(artifact_id, [])


def load_profile(*, profile_name: str, profile_path: Path | None) -> dict[str, Any]:
    path = profile_path or PROFILE_DIR / f"{profile_name}.json"
    profile = json.loads(path.read_text(encoding="utf-8"))
    if profile.get("profile_name") != profile_name and profile_path is None:
        raise ValueError(f"profile_name mismatch in {path}")
    return profile


def build_seed_rows(*, profile: dict[str, Any], seed: int, run_id: str) -> dict[str, list[dict[str, Any]]]:
    reporting_month = profile["reporting_month"]
    companies = profile["companies"]
    sites = profile["sites"]
    products = profile["products"]
    cases = profile["cases"]
    id_start = int(profile.get("id_start", 9001))

    submissions: list[dict[str, Any]] = []
    activity_rows: list[dict[str, Any]] = []
    validation_rows: list[dict[str, Any]] = []
    trace_rows: list[dict[str, Any]] = []

    for offset, case in enumerate(cases):
        row_id = id_start + offset
        sub_id = row_id
        act_id = row_id
        log_id = row_id
        company_id = case.get("company_id", companies[0]["company_id"])
        product_id = case.get("product_id", products[0]["product_id"])
        site_id = case.get("site_id", sites[0]["site_id"])
        review_item = build_review_item(case=case, run_id=run_id, sub_id=sub_id)

        submissions.append(
            {
                "sub_id": sub_id,
                "company_id": company_id,
                "product_id": product_id,
                "site_id": site_id,
                "workflow_status": case.get("workflow_status", "SUBMITTED"),
                "dqr_level": case.get("dqr_level", "Medium"),
                "dqr_reason": case.get("dqr_reason", ""),
                "rfi_reason": case.get("rfi_reason", ""),
                "submission_type": case.get("submission_type", "ACTIVITY"),
                "allocation_method": case.get("allocation_method", "PHYSICAL_MASS"),
                "total_tco2eq": case.get("total_tco2eq", 0),
                "reporting_month": case.get("reporting_month", reporting_month),
                "is_proxy": "0",
            }
        )
        activity_rows.append(
            {
                "act_id": act_id,
                "sub_id": sub_id,
                "raw_input": case["activity"]["raw_input"],
                "normalized_material": case["activity"].get("normalized_material", ""),
                "raw_input_data": case["activity"].get("raw_input_data", ""),
                "total_power": case["activity"].get("total_power", ""),
                "total_lng": case["activity"].get("total_lng", ""),
                "allocated_ratio": case["activity"].get("allocated_ratio", ""),
            }
        )
        validation_rows.append(
            {
                "log_id": log_id,
                "sub_id": sub_id,
                "raw_input": str(case["review"]["raw_value"])[:100],
                "ai_suggestion": str(case["review"].get("ai_suggestion", case["decision"]))[:100],
                "rfi_template_draft": json.dumps(review_item, ensure_ascii=False, sort_keys=True),
                "status": "OPEN",
            }
        )
        trace_rows.append(
            {
                "run_id": run_id,
                "scenario_key": case["scenario_key"],
                "source_type": case["source"]["source_type"],
                "source_ref": case["source"]["source_ref"],
                "source_row_id": case["source"]["source_row_id"],
                "seed_table": "activity_data",
                "seed_pk": act_id,
                "field_path": case["review"]["field_path"],
                "expected_decision": case["decision"],
            }
        )

    return {
        "companies.csv": companies,
        "sites.csv": sites,
        "products.csv": products,
        "submissions.csv": submissions,
        "activity_data.csv": activity_rows,
        "validation_logs.csv": validation_rows,
        "source_to_seed_map.csv": trace_rows,
    }


def build_evaluation_rows(*, profile: dict[str, Any], seed: int, run_id: str) -> dict[str, list[dict[str, Any]]]:
    evaluation = profile["evaluation"]
    baseline_months = list(iter_months(evaluation["baseline_start"], evaluation["baseline_end"]))
    observed_months = list(iter_months(evaluation["baseline_start"], evaluation["current_month"]))
    activity_types = evaluation["activity_types"]
    companies_by_id = {company["company_id"]: company for company in profile["companies"]}
    sites_by_company = {site["company_id"]: site for site in profile["sites"]}
    products_by_company = {product["company_id"]: product for product in profile["products"]}
    company_profiles = [
        build_company_profile_row(company_profile=company_profile, companies_by_id=companies_by_id)
        for company_profile in evaluation["company_profiles"]
    ]
    event_rows = list(evaluation.get("anomaly_events", []))

    baseline_rows: list[dict[str, Any]] = []
    observed_rows: list[dict[str, Any]] = []
    confidence_rows: list[dict[str, Any]] = []
    source_map_rows: list[dict[str, Any]] = []

    for company_profile in company_profiles:
        company_id = company_profile["company_id"]
        site_id = sites_by_company[company_id]["site_id"]
        product_id = products_by_company[company_id]["product_id"]
        line_id = f"LINE-{company_id}-001"

        for activity_type in activity_types:
            meter_id = f"MTR-{company_id}-{activity_type.upper()}-001"
            unit = unit_for_activity(activity_type)
            baseline_intensity = activity_intensity(company_profile, activity_type)

            for period in baseline_months:
                baseline = baseline_observation(
                    company_profile=company_profile,
                    activity_type=activity_type,
                    period=period,
                    seed=seed,
                    baseline_intensity=baseline_intensity,
                )
                baseline_rows.append(
                    {
                        "period": period,
                        "company_id": company_id,
                        "site_id": site_id,
                        "line_id": line_id,
                        "meter_id": meter_id,
                        "product_id": product_id,
                        "activity_type": activity_type,
                        "baseline_amount": baseline["amount"],
                        "unit": unit,
                        "baseline_production": baseline["production"],
                        "baseline_intensity": baseline["intensity"],
                        "baseline_co2e_kg": baseline["co2e_kg"],
                    }
                )

            for period in observed_months:
                observed = baseline_observation(
                    company_profile=company_profile,
                    activity_type=activity_type,
                    period=period,
                    seed=seed,
                    baseline_intensity=baseline_intensity,
                )
                matched_event = find_event(
                    event_rows=event_rows,
                    company_id=company_id,
                    activity_type=activity_type,
                    period=period,
                )
                if matched_event:
                    observed = apply_anomaly_event(observed=observed, event=matched_event, period=period)

                observation_id = f"OBS-{period.replace('-', '')}-{company_id}-{site_id}-{line_id}-{activity_type.upper()}"
                observed_rows.append(
                    {
                        "observation_id": observation_id,
                        "period": period,
                        "company_id": company_id,
                        "site_id": site_id,
                        "line_id": line_id,
                        "meter_id": meter_id,
                        "product_id": product_id,
                        "activity_type": activity_type,
                        "observed_amount": observed["amount"],
                        "unit": unit,
                        "production_volume": observed["production"],
                        "observed_intensity": observed["intensity"],
                        "observed_co2e_kg": observed["co2e_kg"],
                        "is_anomaly": "true" if matched_event else "false",
                        "anomaly_event_id": matched_event["anomaly_event_id"] if matched_event else "",
                    }
                )
                source_map_rows.append(
                    {
                        "run_id": run_id,
                        "observation_id": observation_id,
                        "source_type": "ems_meter_jsonl",
                        "source_ref": f"{activity_type}_readings_{period.replace('-', '_')}.jsonl",
                        "source_row_id": observation_id,
                        "period": period,
                        "company_id": company_id,
                        "field_path": "monthly_observed.observed_amount",
                    }
                )

            confidence_rows.append(
                {
                    "company_id": company_id,
                    "site_id": site_id,
                    "line_id": line_id,
                    "activity_type": activity_type,
                    "period": evaluation["current_month"],
                    "baseline_rows": len(baseline_months),
                    "history_months": len(baseline_months),
                    "peer_rows": peer_rows_for(company_profiles, company_profile, len(baseline_months)),
                    "baseline_confidence": baseline_confidence(company_profile),
                }
            )

    candidate_rows, review_seed_rows = build_anomaly_candidate_rows(
        event_rows=event_rows,
        baseline_rows=baseline_rows,
        observed_rows=observed_rows,
        baseline_start=evaluation["baseline_start"],
        baseline_end=evaluation["baseline_end"],
        created_at="2026-05-29T10:00:00",
    )

    return {
        "company_profiles.csv": company_profiles,
        "monthly_baseline.csv": baseline_rows,
        "monthly_observed.csv": observed_rows,
        "anomaly_events.csv": event_rows,
        "anomaly_candidates.csv": candidate_rows,
        "baseline_confidence.csv": confidence_rows,
        "review_seed_cases.csv": review_seed_rows,
        "source_to_observation_map.csv": source_map_rows,
    }


def build_analysis_rows(
    *,
    profile: dict[str, Any],
    run_id: str,
    evaluation_rows: dict[str, list[dict[str, Any]]],
) -> dict[str, list[dict[str, Any]]]:
    analysis_run_id = "AR-0001"
    analysis_created_at = "2026-05-29T10:00:04"
    candidates = evaluation_rows["anomaly_candidates.csv"]
    observed_rows = evaluation_rows["monthly_observed.csv"]

    initial_results: list[dict[str, Any]] = []
    queue_items: list[dict[str, Any]] = []

    for index, candidate in enumerate(candidates, start=1):
        initial_result_id = f"IAR-{index:04d}"
        target_id = observation_id_for_candidate(candidate=candidate, observed_rows=observed_rows)
        target_type = "monthly_observation"

        initial_results.append(
            {
                "initial_result_id": initial_result_id,
                "analysis_run_id": analysis_run_id,
                "target_type": target_type,
                "target_id": target_id,
                "raw_value": candidate["observed_value"],
                "normalized_value": candidate["observed_value"],
                "metric": candidate["metric"],
                "auto_status": candidate["auto_status"],
                "score": candidate["score"],
                "severity": candidate["severity"],
                "reason_code": candidate["reason_code"],
                "proxy_used": "false",
                "proxy_value": "",
                "proxy_reason": "",
                "created_at": "2026-05-29T10:00:03",
            }
        )
        queue_items.append(
            {
                "queue_item_id": f"RQ-{index:04d}",
                "analysis_run_id": analysis_run_id,
                "initial_result_id": initial_result_id,
                "target_type": target_type,
                "target_id": target_id,
                "item_type": queue_item_type(candidate),
                "auto_status": candidate["auto_status"],
                "review_status": "UNREVIEWED",
                "resolution_status": "OPEN",
                "assigned_to": "",
                "created_at": analysis_created_at,
            }
        )

    next_index = len(initial_results) + 1
    for proxy_case in profile.get("analysis", {}).get("proxy_cases", []):
        initial_result_id = f"IAR-{next_index:04d}"
        target_type = proxy_case["target_type"]
        target_id = proxy_case["target_id"]
        initial_results.append(
            {
                "initial_result_id": initial_result_id,
                "analysis_run_id": analysis_run_id,
                "target_type": target_type,
                "target_id": target_id,
                "raw_value": proxy_case.get("raw_value", ""),
                "normalized_value": proxy_case["normalized_value"],
                "metric": proxy_case["metric"],
                "auto_status": proxy_case["auto_status"],
                "score": proxy_case["score"],
                "severity": proxy_case["severity"],
                "reason_code": proxy_case["reason_code"],
                "proxy_used": "true",
                "proxy_value": proxy_case["proxy_value"],
                "proxy_reason": proxy_case["proxy_reason"],
                "created_at": "2026-05-29T10:00:03",
            }
        )
        queue_items.append(
            {
                "queue_item_id": f"RQ-{next_index:04d}",
                "analysis_run_id": analysis_run_id,
                "initial_result_id": initial_result_id,
                "target_type": target_type,
                "target_id": target_id,
                "item_type": proxy_case["item_type"],
                "auto_status": proxy_case["auto_status"],
                "review_status": "UNREVIEWED",
                "resolution_status": "OPEN",
                "assigned_to": "",
                "created_at": analysis_created_at,
            }
        )
        next_index += 1

    return {
        "analysis_runs.csv": [
            {
                "analysis_run_id": analysis_run_id,
                "artifact_run_id": run_id,
                "profile_name": profile["profile_name"],
                "input_source": "evaluation",
                "started_at": "2026-05-29T10:00:00",
                "finished_at": "2026-05-29T10:00:03",
                "status": "COMPLETED",
            }
        ],
        "initial_analysis_results.csv": initial_results,
        "review_queue_items.csv": queue_items,
    }


def build_review_context_rows(
    *,
    run_id: str,
    seed_rows: dict[str, list[dict[str, Any]]],
    evaluation_rows: dict[str, list[dict[str, Any]]],
    analysis_rows: dict[str, list[dict[str, Any]]],
) -> dict[str, list[dict[str, Any]]]:
    submissions_by_key = {
        (
            str(row["company_id"]),
            str(row["site_id"]),
            str(row["product_id"]),
            str(row["reporting_month"]),
        ): row
        for row in seed_rows["submissions.csv"]
    }
    activities_by_sub_id = {
        str(row["sub_id"]): row
        for row in seed_rows["activity_data.csv"]
    }
    activities_by_act_id = {
        str(row["act_id"]): row
        for row in seed_rows["activity_data.csv"]
    }
    field_path_by_act_id = {
        str(row["seed_pk"]): row["field_path"]
        for row in seed_rows["source_to_seed_map.csv"]
        if row.get("seed_table") == "activity_data"
    }
    observed_by_id = {
        str(row["observation_id"]): row
        for row in evaluation_rows["monthly_observed.csv"]
    }
    initial_by_id = {
        str(row["initial_result_id"]): row
        for row in analysis_rows["initial_analysis_results.csv"]
    }

    links: list[dict[str, Any]] = []
    for queue_item in analysis_rows["review_queue_items.csv"]:
        initial_result = initial_by_id.get(str(queue_item["initial_result_id"]))
        if initial_result is None:
            continue

        seed_activity: dict[str, Any] | None = None
        field_path = ""
        if initial_result["target_type"] == "monthly_observation":
            observed = observed_by_id.get(str(initial_result["target_id"]))
            if observed is None:
                continue
            submission = submissions_by_key.get(
                (
                    str(observed["company_id"]),
                    str(observed["site_id"]),
                    str(observed["product_id"]),
                    str(observed["period"]),
                )
            )
            if submission is None:
                continue
            seed_activity = activities_by_sub_id.get(str(submission["sub_id"]))
            if seed_activity is None:
                continue
            field_path = str(field_path_by_act_id.get(str(seed_activity["act_id"]), ""))
        elif initial_result["target_type"] == "field_value":
            parsed_target = parse_activity_field_target(str(initial_result["target_id"]))
            if parsed_target is None:
                continue
            act_id, field_name = parsed_target
            seed_activity = activities_by_act_id.get(act_id)
            if seed_activity is None:
                continue
            field_path = f"activity_data.{field_name}"
        else:
            continue

        if not field_path:
            continue
        links.append(
            {
                "sub_id": seed_activity["sub_id"],
                "act_id": seed_activity["act_id"],
                "synthetic_bundle_id": run_id,
                "analysis_run_id": initial_result["analysis_run_id"],
                "initial_result_id": initial_result["initial_result_id"],
                "queue_item_id": queue_item["queue_item_id"],
                "field_path": field_path,
                "source": "synthetic_generator",
                "created_at": queue_item["created_at"],
            }
        )

    return {
        "submission_analysis_queue_links.csv": links,
    }


def parse_activity_field_target(target_id: str) -> tuple[str, str] | None:
    if not target_id.startswith("ACT-") or "." not in target_id:
        return None
    act_token, field_name = target_id.split(".", maxsplit=1)
    act_id = act_token.removeprefix("ACT-")
    if not act_id or not field_name:
        return None
    return act_id, field_name


def build_analysis_review_outcome_rows(
    *,
    profile: dict[str, Any],
    analysis_rows: dict[str, list[dict[str, Any]]],
) -> dict[str, list[dict[str, Any]]]:
    outcomes = list(profile.get("analysis", {}).get("review_outcomes", []))
    if not outcomes:
        return {}

    rules = load_review_transition_rules()
    initial_results = analysis_rows["initial_analysis_results.csv"]
    queue_items = analysis_rows["review_queue_items.csv"]
    initial_by_reason: dict[str, dict[str, Any]] = {}
    for initial_result in initial_results:
        initial_by_reason.setdefault(str(initial_result["reason_code"]), initial_result)
    queue_by_initial = {str(item["initial_result_id"]): item for item in queue_items}

    review_events: list[dict[str, Any]] = []
    applied_results: list[dict[str, Any]] = []
    for index, outcome in enumerate(outcomes, start=1):
        reason_code = str(outcome["reason_code"])
        initial_result = initial_by_reason.get(reason_code)
        if initial_result is None:
            raise ValueError(f"review outcome references unknown reason_code: {reason_code}")

        initial_result_id = str(initial_result["initial_result_id"])
        queue_item = queue_by_initial.get(initial_result_id)
        if queue_item is None:
            raise ValueError(f"review outcome references initial result without queue item: {initial_result_id}")

        action = str(outcome["action"]).upper()
        transition = rules.get(action)
        if transition is None:
            raise ValueError(f"review outcome references unknown review action: {action}")

        reviewer_id = str(outcome.get("reviewer_id", "synthetic-generator@local"))
        created_at = str(outcome.get("created_at", "2026-05-29T10:00:05"))
        queue_item_id = str(queue_item["queue_item_id"])
        analysis_run_id = str(initial_result["analysis_run_id"])
        review_event_id = f"REV-{index:04d}"
        review_events.append(
            {
                "review_event_id": review_event_id,
                "analysis_run_id": analysis_run_id,
                "queue_item_id": queue_item_id,
                "reviewer_id": reviewer_id,
                "action": transition.action,
                "review_status": transition.review_status,
                "resolution_status": transition.resolution_status,
                "review_reason": outcome.get("review_reason", f"{action.lower()}_generated"),
                "comment": outcome.get("comment", "generated review outcome"),
                "created_at": created_at,
            }
        )

        if transition.allows_applied_result:
            applied_unit = outcome.get("applied_unit")
            if not applied_unit:
                raise ValueError(f"review outcome for {reason_code}/{action} requires applied_unit")
            applied_results.append(
                {
                    "applied_id": f"APP-{len(applied_results) + 1:04d}",
                    "review_event_id": review_event_id,
                    "analysis_run_id": analysis_run_id,
                    "queue_item_id": queue_item_id,
                    "initial_result_id": initial_result_id,
                    "applied_value": outcome.get("applied_value", final_review_value(initial_result)),
                    "applied_unit": applied_unit,
                    "applied_policy": transition.action,
                    "applied_by": outcome.get("applied_by", reviewer_id),
                    "applied_at": outcome.get("applied_at", created_at),
                }
            )

    rows = {"review_events.jsonl": review_events}
    if applied_results:
        rows["applied_results.jsonl"] = applied_results
    return rows


def final_review_value(initial_result: dict[str, Any]) -> Any:
    for field in ("proxy_value", "normalized_value", "raw_value"):
        value = initial_result.get(field, "")
        if value != "":
            return value
    return ""


def observation_id_for_candidate(
    *,
    candidate: dict[str, Any],
    observed_rows: list[dict[str, Any]],
) -> str:
    for row in observed_rows:
        if (
            str(row["company_id"]) == str(candidate["company_id"])
            and str(row["site_id"]) == str(candidate["site_id"])
            and str(row["line_id"]) == str(candidate["line_id"])
            and str(row["meter_id"]) == str(candidate["meter_id"])
            and str(row["product_id"]) == str(candidate["product_id"])
            and row["activity_type"] == candidate["activity_type"]
            and row["period"] == candidate["period_end"]
        ):
            return str(row["observation_id"])
    return f"OBS-UNKNOWN-{candidate['candidate_id']}"


def queue_item_type(candidate: dict[str, Any]) -> str:
    if candidate["reason_code"] in {"missing", "missing_amount", "unit_error", "period_error"}:
        return "FIELD_REVIEW"
    return "ANOMALY_REVIEW"


def build_company_profile_row(
    *,
    company_profile: dict[str, Any],
    companies_by_id: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    company = companies_by_id[company_profile["company_id"]]
    return {
        "company_id": company_profile["company_id"],
        "company_name": company["company_name"],
        "tier": f"tier{company['tier_level']}",
        "company_type": company_profile["company_type"],
        "size_class": company_profile["size_class"],
        "data_quality_level": company_profile["data_quality_level"],
        "region": company_profile["region"],
        "production_volatility": company_profile["production_volatility"],
        "seasonality_strength": company_profile["seasonality_strength"],
        "reporting_delay_probability": company_profile["reporting_delay_probability"],
        "missing_rate": company_profile["missing_rate"],
        "unit_error_rate": company_profile["unit_error_rate"],
        "site_alias_rate": company_profile["site_alias_rate"],
        "_base_production": company_profile["base_production"],
    }


def baseline_observation(
    *,
    company_profile: dict[str, Any],
    activity_type: str,
    period: str,
    seed: int,
    baseline_intensity: float,
) -> dict[str, float]:
    index = month_index(period)
    seasonal = math.sin((2 * math.pi * (index % 12)) / 12)
    noise = stable_noise(seed, company_profile["company_id"], activity_type, period)
    production = float(company_profile["_base_production"]) * (
        1
        + float(company_profile["seasonality_strength"]) * seasonal
        + float(company_profile["production_volatility"]) * 0.3 * noise
    )
    production = max(production, 1.0)
    amount = production * baseline_intensity
    co2e_kg = amount * co2e_factor(activity_type)
    return rounded_observation(production=production, amount=amount, co2e_kg=co2e_kg)


def apply_anomaly_event(*, observed: dict[str, float], event: dict[str, Any], period: str) -> dict[str, float]:
    anomaly_type = event["anomaly_type"]
    amount = observed["amount"]
    production = observed["production"]

    if anomaly_type == "intensity_spike":
        amount *= 1.625
        production *= 0.96
    elif anomaly_type == "gradual_drift":
        drift_step = months_between(event["start_period"], period) + 1
        amount *= 1 + (0.18 * drift_step)
    elif anomaly_type == "unit_error":
        amount *= 1000

    co2e_kg = amount * observed["co2e_kg"] / observed["amount"] if observed["amount"] else 0
    return rounded_observation(production=production, amount=amount, co2e_kg=co2e_kg)


def rounded_observation(*, production: float, amount: float, co2e_kg: float) -> dict[str, float]:
    return {
        "production": round(production, 3),
        "amount": round(amount, 3),
        "intensity": round(amount / production, 6),
        "co2e_kg": round(co2e_kg, 3),
    }


def activity_intensity(company_profile: dict[str, Any], activity_type: str) -> float:
    base = {
        "electricity": 2.4,
        "natural_gas": 0.18,
        "steam": 0.012,
        "diesel": 0.035,
    }[activity_type]
    size_multiplier = {
        "enterprise": 1.25,
        "large": 1.0,
        "mid": 0.78,
        "small": 0.48,
    }[company_profile["size_class"]]
    type_multiplier = {
        "buyer": 1.15,
        "material_supplier": 1.08,
        "large_supplier": 1.0,
        "mid_supplier": 0.9,
        "small_supplier": 0.75,
        "logistics_supplier": 2.5 if activity_type == "diesel" else 0.35,
        "office_only_supplier": 0.18 if activity_type != "diesel" else 0.05,
    }.get(company_profile["company_type"], 1.0)
    return base * size_multiplier * type_multiplier


def unit_for_activity(activity_type: str) -> str:
    return {
        "electricity": "kWh",
        "natural_gas": "Nm3",
        "steam": "ton",
        "diesel": "L",
    }[activity_type]


def co2e_factor(activity_type: str) -> float:
    return {
        "electricity": 0.45,
        "natural_gas": 2.1,
        "steam": 100.0,
        "diesel": 2.68,
    }[activity_type]


def find_event(
    *,
    event_rows: list[dict[str, Any]],
    company_id: int,
    activity_type: str,
    period: str,
) -> dict[str, Any] | None:
    for event in event_rows:
        if (
            event["company_id"] == company_id
            and event["activity_type"] == activity_type
            and event["start_period"] <= period <= event["end_period"]
        ):
            return event
    return None


def baseline_confidence(company_profile: dict[str, Any]) -> str:
    if company_profile["data_quality_level"] == "low" or company_profile["size_class"] == "small":
        return "low"
    if company_profile["data_quality_level"] == "high" and company_profile["size_class"] in {"enterprise", "large"}:
        return "high"
    return "medium"


def peer_rows_for(
    company_profiles: list[dict[str, Any]],
    company_profile: dict[str, Any],
    history_months: int,
) -> int:
    peer_count = sum(
        1
        for peer in company_profiles
        if peer["company_type"] == company_profile["company_type"]
        and peer["company_id"] != company_profile["company_id"]
    )
    return peer_count * history_months


def iter_months(start: str, end: str) -> Iterable[str]:
    start_year, start_month = parse_month(start)
    end_year, end_month = parse_month(end)
    year = start_year
    month = start_month
    while (year, month) <= (end_year, end_month):
        yield f"{year:04d}-{month:02d}"
        month += 1
        if month > 12:
            year += 1
            month = 1


def month_index(period: str) -> int:
    return months_between("2024-01", period)


def months_between(start: str, end: str) -> int:
    start_year, start_month = parse_month(start)
    end_year, end_month = parse_month(end)
    return ((end_year - start_year) * 12) + (end_month - start_month)


def parse_month(period: str) -> tuple[int, int]:
    year, month = period.split("-")
    return int(year), int(month)


def stable_noise(seed: int, *parts: Any) -> float:
    raw = "|".join(str(part) for part in (seed, *parts))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    normalized = int(digest[:8], 16) / 0xFFFFFFFF
    return (normalized * 2) - 1


def build_review_item(*, case: dict[str, Any], run_id: str, sub_id: int) -> dict[str, Any]:
    review = case["review"]
    return {
        "field_path": review["field_path"],
        "field_label": review["field_label"],
        "raw_value": review["raw_value"],
        "normalized_value": review.get("normalized_value", review["raw_value"]),
        "engine": "synthetic_import",
        "decision": case["decision"],
        "candidate_json": review.get("candidate_json", []),
        "confidence": review.get("confidence"),
        "ai_status": "not_run",
        "admin_action": review["admin_action"],
        "rfi_template_draft": review.get("rfi_template_draft"),
        "status": "open",
        "source": {
            "run_id": run_id,
            "sub_id": sub_id,
            "source_type": case["source"]["source_type"],
            "source_ref": case["source"]["source_ref"],
            "source_row_id": case["source"]["source_row_id"],
            "scenario_key": case["scenario_key"],
        },
    }


def write_csv(path: Path, headers: list[str], rows: Iterable[dict[str, Any]]) -> int:
    materialized = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(materialized)
    return len(materialized)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
