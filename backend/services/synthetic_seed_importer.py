from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from sqlalchemy.orm import Session

from database.models import ActivityData, Company, Product, Site, Submission, ValidationLog

MIN_SYNTHETIC_ID = 9000


@dataclass(frozen=True)
class SyntheticSeedImportResult:
    run_id: str
    run_dir: Path
    record_counts: dict[str, int]


def import_synthetic_seed_run(db: Session, run_dir: Path | str) -> SyntheticSeedImportResult:
    resolved_run_dir = Path(run_dir)
    manifest = load_manifest(resolved_run_dir)
    run_id = str(manifest.get("run_id") or resolved_run_dir.name)
    bundle_id = str(manifest.get("bundle_id") or run_id)

    record_counts: dict[str, int] = {}
    for spec in IMPORT_SPECS:
        rows = read_csv(resolved_run_dir / "db_seed" / spec.file_name)
        for row in rows:
            spec.validate(row)
            record = spec.build(row)
            attach_synthetic_bundle_id(record=record, bundle_id=bundle_id)
            db.merge(record)
        record_counts[spec.result_key] = len(rows)

    db.commit()
    return SyntheticSeedImportResult(run_id=run_id, run_dir=resolved_run_dir, record_counts=record_counts)


def load_manifest(run_dir: Path) -> dict[str, Any]:
    path = run_dir / "manifest.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing synthetic seed manifest: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing synthetic seed file: {path}")
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def none_if_blank(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value if value else None


def int_or_none(value: str | None) -> int | None:
    value = none_if_blank(value)
    return int(value) if value is not None else None


def float_or_none(value: str | None) -> float | None:
    value = none_if_blank(value)
    return float(value) if value is not None else None


def bool_from_seed(value: str | None) -> bool:
    normalized = (value or "").strip().lower()
    return normalized in {"1", "true", "y", "yes"}


def attach_synthetic_bundle_id(*, record: Any, bundle_id: str) -> None:
    if hasattr(record, "synthetic_bundle_id"):
        record.synthetic_bundle_id = bundle_id


def build_company(row: dict[str, str]) -> Company:
    return Company(
        company_id=int(row["company_id"]),
        company_name=row["company_name"],
        tier_level=int_or_none(row.get("tier_level")) or 1,
    )


def build_site(row: dict[str, str]) -> Site:
    return Site(
        site_id=int(row["site_id"]),
        company_id=int(row["company_id"]),
        site_name=row["site_name"],
        is_active=bool_from_seed(row.get("is_active")),
        note=none_if_blank(row.get("note")),
    )


def build_product(row: dict[str, str]) -> Product:
    return Product(
        product_id=int(row["product_id"]),
        product_name=row["product_name"],
        company_id=int(row["company_id"]),
    )


def build_submission(row: dict[str, str]) -> Submission:
    return Submission(
        sub_id=int(row["sub_id"]),
        company_id=int(row["company_id"]),
        product_id=int_or_none(row.get("product_id")),
        site_id=int_or_none(row.get("site_id")),
        workflow_status=none_if_blank(row.get("workflow_status")) or "SUBMITTED",
        dqr_level=none_if_blank(row.get("dqr_level")) or "Medium",
        dqr_reason=none_if_blank(row.get("dqr_reason")),
        rfi_reason=none_if_blank(row.get("rfi_reason")),
        submission_type=none_if_blank(row.get("submission_type")) or "ACTIVITY",
        allocation_method=none_if_blank(row.get("allocation_method")),
        total_tco2eq=float_or_none(row.get("total_tco2eq")) or 0.0,
        reporting_month=row["reporting_month"],
        is_proxy=bool_from_seed(row.get("is_proxy")),
    )


def build_activity(row: dict[str, str]) -> ActivityData:
    return ActivityData(
        act_id=int(row["act_id"]),
        sub_id=int(row["sub_id"]),
        raw_input=none_if_blank(row.get("raw_input")),
        normalized_material=none_if_blank(row.get("normalized_material")),
        raw_input_data=float_or_none(row.get("raw_input_data")),
        total_power=float_or_none(row.get("total_power")),
        total_lng=float_or_none(row.get("total_lng")),
        allocated_ratio=float_or_none(row.get("allocated_ratio")),
    )


def build_validation_log(row: dict[str, str]) -> ValidationLog:
    return ValidationLog(
        log_id=int(row["log_id"]),
        sub_id=int(row["sub_id"]),
        raw_input=none_if_blank(row.get("raw_input")),
        ai_suggestion=none_if_blank(row.get("ai_suggestion")),
        rfi_template_draft=none_if_blank(row.get("rfi_template_draft")),
        status=none_if_blank(row.get("status")) or "OPEN",
    )


def require_synthetic_ids(*field_names: str) -> Callable[[dict[str, str]], None]:
    def validate(row: dict[str, str]) -> None:
        for field_name in field_names:
            value = int_or_none(row.get(field_name))
            if value is not None and value < MIN_SYNTHETIC_ID:
                raise ValueError(f"{field_name} must be a synthetic id >= {MIN_SYNTHETIC_ID}: {value}")

    return validate


@dataclass(frozen=True)
class ImportSpec:
    file_name: str
    result_key: str
    build: Callable[[dict[str, str]], Any]
    validate: Callable[[dict[str, str]], None]


IMPORT_SPECS = (
    ImportSpec("companies.csv", "companies", build_company, require_synthetic_ids("company_id")),
    ImportSpec("sites.csv", "sites", build_site, require_synthetic_ids("site_id", "company_id")),
    ImportSpec("products.csv", "products", build_product, require_synthetic_ids("product_id", "company_id")),
    ImportSpec(
        "submissions.csv",
        "submissions",
        build_submission,
        require_synthetic_ids("sub_id", "company_id", "product_id", "site_id"),
    ),
    ImportSpec("activity_data.csv", "activity_data", build_activity, require_synthetic_ids("act_id", "sub_id")),
    ImportSpec("validation_logs.csv", "validation_logs", build_validation_log, require_synthetic_ids("log_id", "sub_id")),
)
