from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .schema import DB_SEED_HEADERS, SOURCE_TRACE_HEADERS

GENERATOR_NAME = "rkbuhtig_synthetic_db_seed"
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
    db_seed_dir = out_dir / "db_seed"
    trace_dir = out_dir / "source_trace"
    db_seed_dir.mkdir(parents=True, exist_ok=True)
    trace_dir.mkdir(parents=True, exist_ok=True)

    rows = build_seed_rows(profile=profile, seed=seed, run_id=run_id)
    record_counts: dict[str, int] = {}
    for file_name, headers in DB_SEED_HEADERS.items():
        record_counts[f"db_seed/{file_name}"] = write_csv(db_seed_dir / file_name, headers, rows[file_name])
    for file_name, headers in SOURCE_TRACE_HEADERS.items():
        record_counts[f"source_trace/{file_name}"] = write_csv(trace_dir / file_name, headers, rows[file_name])

    manifest = {
        "generator": GENERATOR_NAME,
        "phase": "db_seed_contract_v1",
        "seed": seed,
        "run_id": run_id,
        "profile": profile["profile_name"],
        "output_contract": ["db_seed", "source_trace"],
        "db_seed_files": list(DB_SEED_HEADERS),
        "source_trace_files": list(SOURCE_TRACE_HEADERS),
        "notes": "Synthetic files match this repo's seed/import contract; they do not write to the database.",
    }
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
