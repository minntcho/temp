from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .artifact_manifest import ArtifactEntry, ExportEntry
from .generator import write_artifact_jsonl, write_csv, write_csv_export_entry, write_json
from .schema import ANALYSIS_HEADERS

DETECTOR_VERSION = "injection_detector_stub_v1"
PROXY_POLICY_VERSION = "company_baseline_proxy_v1"
ANALYSIS_ARTIFACT_ROLE = "analysis"


@dataclass(frozen=True)
class InjectionAnalysisResult:
    analysis_run_id: str
    record_counts: dict[str, int]


def analyze_injection_batch(*, run_dir: Path, batch_id: str) -> InjectionAnalysisResult:
    analysis_export_dir = run_dir / "exports" / "analysis"
    analysis_metadata_dir = run_dir / "analysis"
    batch_dir = run_dir / "injections" / batch_id
    batch = load_json(batch_dir / "injection_batch.json")
    submitted_rows = read_csv(batch_dir / "submitted_rows.csv")
    expected_effects = {row["target_id"]: row for row in read_csv(batch_dir / "expected_effects.csv")}

    analysis_runs = read_csv(analysis_export_dir / "analysis_runs.csv")
    initial_results = read_csv(analysis_export_dir / "initial_analysis_results.csv")
    queue_items = read_csv(analysis_export_dir / "review_queue_items.csv")

    analysis_run_id = next_analysis_run_id(analysis_runs)
    created_at = batch["created_at"]

    analysis_runs.append(
        {
            "analysis_run_id": analysis_run_id,
            "artifact_run_id": batch["artifact_run_id"],
            "profile_name": batch["profile_name"],
            "input_source": "injection_batch",
            "started_at": created_at,
            "finished_at": created_at,
            "status": "COMPLETED",
        }
    )

    next_initial_index = len(initial_results) + 1
    next_queue_index = len(queue_items) + 1
    for submitted_row in submitted_rows:
        expected_effect = expected_effects[submitted_row["source_row_id"]]
        initial_result_id = f"IAR-{next_initial_index:04d}"
        initial_result = build_initial_result(
            analysis_run_id=analysis_run_id,
            initial_result_id=initial_result_id,
            submitted_row=submitted_row,
            expected_effect=expected_effect,
            created_at=created_at,
        )
        initial_results.append(initial_result)
        next_initial_index += 1

        item_type = expected_effect["expected_queue_item_type"]
        if item_type:
            queue_items.append(
                {
                    "queue_item_id": f"RQ-{next_queue_index:04d}",
                    "analysis_run_id": analysis_run_id,
                    "initial_result_id": initial_result_id,
                    "target_type": initial_result["target_type"],
                    "target_id": initial_result["target_id"],
                    "item_type": item_type,
                    "auto_status": initial_result["auto_status"],
                    "review_status": "UNREVIEWED",
                    "resolution_status": "OPEN",
                    "assigned_to": "",
                    "created_at": created_at,
                }
            )
            next_queue_index += 1

    write_csv(analysis_export_dir / "analysis_runs.csv", ANALYSIS_HEADERS["analysis_runs.csv"], analysis_runs)
    write_csv(
        analysis_export_dir / "initial_analysis_results.csv",
        ANALYSIS_HEADERS["initial_analysis_results.csv"],
        initial_results,
    )
    write_csv(
        analysis_export_dir / "review_queue_items.csv",
        ANALYSIS_HEADERS["review_queue_items.csv"],
        queue_items,
    )
    append_analysis_run_metadata(
        analysis_dir=analysis_metadata_dir,
        analysis_run_id=analysis_run_id,
        batch=batch,
    )
    record_counts = {
        "exports/analysis/analysis_runs.csv": len(analysis_runs),
        "exports/analysis/initial_analysis_results.csv": len(initial_results),
        "exports/analysis/review_queue_items.csv": len(queue_items),
    }
    write_analysis_jsonl_artifacts(
        run_dir=run_dir,
        rows_by_file={
            "analysis_runs.csv": analysis_runs,
            "initial_analysis_results.csv": initial_results,
            "review_queue_items.csv": queue_items,
        },
        record_counts=record_counts,
    )

    return InjectionAnalysisResult(
        analysis_run_id=analysis_run_id,
        record_counts=record_counts,
    )


def write_analysis_jsonl_artifacts(
    *,
    run_dir: Path,
    rows_by_file: dict[str, list[dict[str, str]]],
    record_counts: dict[str, int],
) -> list[ArtifactEntry]:
    analysis_dir = run_dir / "exports" / ANALYSIS_ARTIFACT_ROLE
    artifact_entries = [
        write_artifact_jsonl(
            out_dir=run_dir,
            role=ANALYSIS_ARTIFACT_ROLE,
            file_name=file_name,
            headers=ANALYSIS_HEADERS[file_name],
            rows=rows,
            record_counts=record_counts,
        )
        for file_name, rows in rows_by_file.items()
    ]
    export_entries = [
        write_csv_export_entry(
            out_dir=run_dir,
            file_name=file_name,
            path=analysis_dir / file_name,
        )
        for file_name in rows_by_file
    ]
    update_manifest_with_analysis_artifacts(
        run_dir=run_dir,
        artifact_entries=artifact_entries,
        export_entries=export_entries,
    )
    return artifact_entries


def update_manifest_with_analysis_artifacts(
    *,
    run_dir: Path,
    artifact_entries: list[ArtifactEntry],
    export_entries: list[ExportEntry],
) -> None:
    manifest = load_json(run_dir / "manifest.json")
    analysis_artifact_ids = {entry.artifact_id for entry in artifact_entries}
    existing_artifacts = [
        artifact
        for artifact in manifest.get("artifacts", [])
        if artifact.get("artifact_id") not in analysis_artifact_ids
    ]
    manifest["artifacts"] = existing_artifacts + [entry.to_dict() for entry in artifact_entries]
    analysis_export_ids = {entry.export_id for entry in export_entries}
    existing_exports = [
        export
        for export in manifest.get("exports", [])
        if export.get("export_id") not in analysis_export_ids
    ]
    manifest["exports"] = existing_exports + [entry.to_dict() for entry in export_entries]

    output_contract = list(manifest.get("output_contract", []))
    if ANALYSIS_ARTIFACT_ROLE not in output_contract:
        output_contract.append(ANALYSIS_ARTIFACT_ROLE)
    manifest["output_contract"] = output_contract
    write_json(run_dir / "manifest.json", manifest)


def build_initial_result(
    *,
    analysis_run_id: str,
    initial_result_id: str,
    submitted_row: dict[str, str],
    expected_effect: dict[str, str],
    created_at: str,
) -> dict[str, str]:
    effect_type = expected_effect["effect_type"]
    raw_value = raw_value_for_effect(submitted_row=submitted_row, effect_type=effect_type)
    proxy_used = effect_type == "missing_amount_proxy"
    proxy_value = proxy_value_for(submitted_row) if proxy_used else ""
    normalized_value = proxy_value if proxy_used else raw_value

    auto_status = expected_effect["expected_auto_status"] or "AUTO_CLEAR"
    return {
        "initial_result_id": initial_result_id,
        "analysis_run_id": analysis_run_id,
        "target_type": "submitted_activity_row",
        "target_id": submitted_row["source_row_id"],
        "raw_value": raw_value,
        "normalized_value": normalized_value,
        "metric": metric_for_effect(effect_type),
        "auto_status": auto_status,
        "score": score_for_status(auto_status),
        "severity": severity_for_status(auto_status),
        "reason_code": reason_code_for_effect(effect_type),
        "proxy_used": "true" if proxy_used else "false",
        "proxy_value": proxy_value,
        "proxy_reason": "company_baseline_proxy" if proxy_used else "",
        "created_at": created_at,
    }


def append_analysis_run_metadata(*, analysis_dir: Path, analysis_run_id: str, batch: dict[str, Any]) -> None:
    path = analysis_dir / "analysis_run_metadata.json"
    if path.exists():
        metadata = load_json(path)
    else:
        metadata = {"runs": []}

    metadata["runs"].append(
        {
            "analysis_run_id": analysis_run_id,
            "batch_id": batch["batch_id"],
            "input_source": "injection_batch",
            "detector_version": DETECTOR_VERSION,
            "proxy_policy_version": PROXY_POLICY_VERSION,
            "scenario_id": batch["scenario_id"],
            "scenario_version": batch["scenario_version"],
            "random_seed": batch["random_seed"],
            "created_at": batch["created_at"],
        }
    )
    write_json(path, metadata)


def raw_value_for_effect(*, submitted_row: dict[str, str], effect_type: str) -> str:
    if effect_type == "unit_error_blocked":
        return submitted_row["total_lng"]
    return submitted_row["total_power"]


def proxy_value_for(submitted_row: dict[str, str]) -> str:
    company_component = int(submitted_row["company_id"]) % 100
    return str(12000 + company_component * 100)


def metric_for_effect(effect_type: str) -> str:
    return {
        "normal_monthly_submission": "submitted_emission_input",
        "missing_amount_proxy": "electricity_amount",
        "electricity_intensity_spike": "electricity_intensity",
        "unit_error_blocked": "natural_gas_amount",
    }.get(effect_type, "submitted_value")


def reason_code_for_effect(effect_type: str) -> str:
    return {
        "normal_monthly_submission": "normal_submission",
        "missing_amount_proxy": "missing_amount",
        "electricity_intensity_spike": "intensity_spike",
        "unit_error_blocked": "unit_error",
    }.get(effect_type, effect_type)


def score_for_status(auto_status: str) -> str:
    return {
        "AUTO_CLEAR": "0.05",
        "AUTO_WATCH": "0.62",
        "AUTO_SUSPECTED": "0.91",
        "AUTO_BLOCKED": "0.95",
    }.get(auto_status, "0")


def severity_for_status(auto_status: str) -> str:
    return {
        "AUTO_CLEAR": "LOW",
        "AUTO_WATCH": "MEDIUM",
        "AUTO_SUSPECTED": "HIGH",
        "AUTO_BLOCKED": "HIGH",
    }.get(auto_status, "LOW")


def next_analysis_run_id(analysis_runs: list[dict[str, str]]) -> str:
    max_id = 0
    for run in analysis_runs:
        prefix, _, number = run["analysis_run_id"].partition("-")
        if prefix == "AR" and number.isdigit():
            max_id = max(max_id, int(number))
    return f"AR-{max_id + 1:04d}"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
