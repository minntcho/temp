from __future__ import annotations

import csv
import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .artifact_manifest import ArtifactEntry
from .generator import project_jsonl_row, write_csv, write_json
from .jsonl_io import write_jsonl
from .schema import INJECTION_HEADERS

SCENARIO_DIR = Path(__file__).parent / "profiles" / "injections"
INJECTION_ARTIFACT_ROLE = "injections"
INJECTION_BATCH_FIELDS = [
    "batch_id",
    "baseline_seed_id",
    "artifact_run_id",
    "profile_name",
    "scenario_id",
    "scenario_version",
    "period",
    "mode",
    "random_seed",
    "row_count",
    "created_at",
    "status",
]


@dataclass(frozen=True)
class InjectionBatchResult:
    batch_id: str
    batch_dir: Path
    record_counts: dict[str, int]


def generate_injection_batch(
    *,
    run_dir: Path,
    period: str,
    seed: int | None = None,
    scenario_name: str = "monthly_variation",
    scenario_path: Path | None = None,
) -> InjectionBatchResult:
    scenario = load_injection_scenario(scenario_name=scenario_name, scenario_path=scenario_path)
    resolved_seed = seed if seed is not None else random.SystemRandom().randint(1, 9999)
    batch_id = f"IB-{period.replace('-', '')}-{resolved_seed:04d}"
    batch_dir = run_dir / "injections" / batch_id
    batch_dir.mkdir(parents=True, exist_ok=True)

    manifest = load_run_manifest(run_dir)
    rows = build_injection_rows(
        batch_id=batch_id,
        period=period,
        seed=resolved_seed,
        scenario=scenario,
    )

    record_counts: dict[str, int] = {}
    for file_name, headers in INJECTION_HEADERS.items():
        record_counts[f"injections/{batch_id}/{file_name}"] = write_csv(
            batch_dir / file_name,
            headers,
            rows[file_name],
        )

    batch = {
        "batch_id": batch_id,
        "baseline_seed_id": f"BS-{run_dir.name}",
        "artifact_run_id": run_dir.name,
        "profile_name": manifest.get("profile", ""),
        "scenario_id": scenario["scenario_id"],
        "scenario_version": scenario["scenario_version"],
        "period": period,
        "mode": "live_random" if seed is None else scenario.get("mode", "seeded_random"),
        "random_seed": resolved_seed,
        "row_count": len(rows["submitted_rows.csv"]),
        "created_at": scenario.get("created_at", "2026-05-29T12:00:00"),
        "status": "CREATED",
    }
    write_json(batch_dir / "injection_batch.json", batch)
    write_injection_jsonl_artifacts(run_dir=run_dir, record_counts=record_counts)

    return InjectionBatchResult(batch_id=batch_id, batch_dir=batch_dir, record_counts=record_counts)


def load_injection_scenario(*, scenario_name: str, scenario_path: Path | None) -> dict[str, Any]:
    path = scenario_path or SCENARIO_DIR / f"{scenario_name}.json"
    scenario = json.loads(path.read_text(encoding="utf-8"))
    if scenario_path is None and scenario.get("scenario_name") != scenario_name:
        raise ValueError(f"scenario_name mismatch in {path}")
    return scenario


def load_run_manifest(run_dir: Path) -> dict[str, Any]:
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"missing baseline manifest: {manifest_path}")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def build_injection_rows(
    *,
    batch_id: str,
    period: str,
    seed: int,
    scenario: dict[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    rng = random.Random(stable_seed(seed=seed, scenario_id=scenario["scenario_id"], period=period))
    submitted_rows: list[dict[str, Any]] = []
    expected_rows: list[dict[str, Any]] = []
    trace_rows: list[dict[str, Any]] = []

    for index, effect in enumerate(scenario["effects"], start=1):
        source_row_id = f"SRC-{period.replace('-', '')}-{seed:04d}-{index:06d}"
        submitted = build_submitted_row(
            batch_id=batch_id,
            source_row_id=source_row_id,
            period=period,
            effect=effect,
            rng=rng,
        )
        submitted_rows.append(submitted)
        expected_rows.append(
            {
                "batch_id": batch_id,
                "target_id": source_row_id,
                "effect_type": effect["effect_type"],
                "expected_auto_status": effect.get("expected_auto_status", ""),
                "expected_queue_item_type": effect.get("expected_queue_item_type", ""),
                "expected_delta_direction": effect.get("expected_delta_direction", "none"),
                "note": effect.get("note", ""),
            }
        )
        trace_rows.append(
            {
                "batch_id": batch_id,
                "scenario_id": scenario["scenario_id"],
                "source_type": submitted["source_type"],
                "source_ref": f"{scenario['scenario_id']}_{period.replace('-', '_')}.csv",
                "source_row_id": source_row_id,
                "source_table": "submitted_rows",
                "source_pk": source_row_id,
                "field_path": effect.get("field_path", "submitted_rows.total_power"),
                "expected_effect": effect["effect_type"],
            }
        )

    return {
        "submitted_rows.csv": submitted_rows,
        "expected_effects.csv": expected_rows,
        "source_trace.csv": trace_rows,
    }


def write_injection_jsonl_artifacts(*, run_dir: Path, record_counts: dict[str, int]) -> list[ArtifactEntry]:
    artifact_rows = collect_injection_artifact_rows(run_dir)
    artifacts_dir = run_dir / "artifacts" / INJECTION_ARTIFACT_ROLE
    artifact_entries: list[ArtifactEntry] = []

    for artifact_id, rows in artifact_rows.items():
        path = artifacts_dir / f"{artifact_id}.jsonl"
        stats = write_jsonl(path, rows)
        record_counts[f"artifacts/{INJECTION_ARTIFACT_ROLE}/{artifact_id}.jsonl"] = stats.row_count
        artifact_entries.append(
            ArtifactEntry.from_file(
                artifact_id=artifact_id,
                schema_version="1.0",
                bundle_root=run_dir,
                path=path,
                role=INJECTION_ARTIFACT_ROLE,
            )
        )

    update_manifest_with_injection_artifacts(run_dir=run_dir, artifact_entries=artifact_entries)
    return artifact_entries


def collect_injection_artifact_rows(run_dir: Path) -> dict[str, list[dict[str, Any]]]:
    rows_by_artifact: dict[str, list[dict[str, Any]]] = {
        "injection_batches": [],
        "submitted_rows": [],
        "expected_effects": [],
        "source_trace": [],
    }
    injections_dir = run_dir / "injections"
    if not injections_dir.exists():
        return rows_by_artifact

    for batch_dir in sorted(path for path in injections_dir.iterdir() if path.is_dir()):
        batch_path = batch_dir / "injection_batch.json"
        if not batch_path.exists():
            continue
        batch = json.loads(batch_path.read_text(encoding="utf-8"))
        rows_by_artifact["injection_batches"].append(project_jsonl_row(row=batch, headers=INJECTION_BATCH_FIELDS))

        for file_name, headers in INJECTION_HEADERS.items():
            artifact_id = Path(file_name).stem
            rows_by_artifact[artifact_id].extend(
                project_jsonl_row(row=row, headers=headers) for row in read_csv_rows(batch_dir / file_name)
            )

    return rows_by_artifact


def update_manifest_with_injection_artifacts(*, run_dir: Path, artifact_entries: list[ArtifactEntry]) -> None:
    manifest = load_run_manifest(run_dir)
    injection_artifact_ids = {entry.artifact_id for entry in artifact_entries}
    existing_artifacts = [
        artifact
        for artifact in manifest.get("artifacts", [])
        if artifact.get("artifact_id") not in injection_artifact_ids
    ]
    manifest["artifacts"] = existing_artifacts + [entry.to_dict() for entry in artifact_entries]

    output_contract = list(manifest.get("output_contract", []))
    if INJECTION_ARTIFACT_ROLE not in output_contract:
        output_contract.append(INJECTION_ARTIFACT_ROLE)
    manifest["output_contract"] = output_contract
    write_json(run_dir / "manifest.json", manifest)


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def build_submitted_row(
    *,
    batch_id: str,
    source_row_id: str,
    period: str,
    effect: dict[str, Any],
    rng: random.Random,
) -> dict[str, Any]:
    total_power = varied_value(effect.get("total_power_base"), effect.get("power_variance", 0.0), rng)
    total_lng = varied_value(effect.get("total_lng_base"), effect.get("lng_variance", 0.0), rng)
    return {
        "batch_id": batch_id,
        "source_row_id": source_row_id,
        "company_id": effect["company_id"],
        "site_id": effect["site_id"],
        "product_id": effect["product_id"],
        "period": period,
        "material_name": effect["material_name"],
        "total_power": total_power,
        "total_lng": total_lng,
        "unit_hint": effect.get("unit_hint", ""),
        "source_type": effect["source_type"],
        "effect_type": effect["effect_type"],
    }


def varied_value(base_value: Any, variance: float, rng: random.Random) -> str:
    if base_value in (None, ""):
        return ""
    numeric_base = float(base_value)
    factor = 1 + rng.uniform(-variance, variance)
    value = numeric_base * factor
    if value.is_integer():
        return str(int(value))
    return f"{value:.3f}".rstrip("0").rstrip(".")


def stable_seed(*, seed: int, scenario_id: str, period: str) -> int:
    digest = hashlib.sha256(f"{seed}:{scenario_id}:{period}".encode("utf-8")).hexdigest()
    return int(digest[:16], 16)
