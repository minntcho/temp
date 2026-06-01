from __future__ import annotations

import argparse
from pathlib import Path

from .generator import generate_db_seed_run
from .injection_analysis import analyze_injection_batch
from .injection_batches import generate_injection_batch
from .manifest_validator import ManifestValidationError, validate_manifest_bundle


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tools.synthetic_data",
        description="Generate DB-shaped synthetic seed files for the ESG review dashboard.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="Generate a synthetic DB seed run")
    generate.add_argument("--profile", type=Path, default=None, help="Path to a profile JSON file")
    generate.add_argument("--profile-name", default="review_smoke", help="Bundled profile name")
    generate.add_argument("--out-dir", type=Path, required=True)
    generate.add_argument("--seed", type=int, default=1)
    generate.set_defaults(handler=handle_generate)

    inject = subparsers.add_parser("inject", help="Generate an injection batch for an existing synthetic run")
    inject.add_argument("--run-dir", type=Path, required=True)
    inject.add_argument("--scenario", type=Path, default=None, help="Path to an injection scenario JSON file")
    inject.add_argument("--scenario-name", default="monthly_variation", help="Bundled injection scenario name")
    inject.add_argument("--period", required=True, help="Period to inject, formatted as YYYY-MM")
    inject.add_argument("--seed", type=int, default=None, help="Optional random seed; omitted seed is saved in the batch")
    inject.set_defaults(handler=handle_inject)

    analyze_injection = subparsers.add_parser(
        "analyze-injection",
        help="Project an injection batch into analysis run artifacts",
    )
    analyze_injection.add_argument("--run-dir", type=Path, required=True)
    analyze_injection.add_argument("--batch-id", required=True)
    analyze_injection.set_defaults(handler=handle_analyze_injection)

    validate = subparsers.add_parser("validate", help="Validate a generated artifact bundle manifest")
    validate.add_argument("--run-dir", type=Path, required=True)
    validate.set_defaults(handler=handle_validate)

    return parser


def handle_generate(args: argparse.Namespace) -> int:
    result = generate_db_seed_run(
        out_dir=args.out_dir,
        seed=args.seed,
        profile_name=args.profile_name,
        profile_path=args.profile,
    )
    print(f"[OK] synthetic DB seed generated: {result.out_dir.resolve()}")
    print(f"[OK] run_id: {result.run_id}")
    return 0


def handle_inject(args: argparse.Namespace) -> int:
    result = generate_injection_batch(
        run_dir=args.run_dir,
        period=args.period,
        seed=args.seed,
        scenario_name=args.scenario_name,
        scenario_path=args.scenario,
    )
    print(f"[OK] injection batch generated: {result.batch_dir.resolve()}")
    print(f"[OK] batch_id: {result.batch_id}")
    return 0


def handle_analyze_injection(args: argparse.Namespace) -> int:
    result = analyze_injection_batch(run_dir=args.run_dir, batch_id=args.batch_id)
    print(f"[OK] injection analysis generated: {args.run_dir.resolve() / 'analysis'}")
    print(f"[OK] analysis_run_id: {result.analysis_run_id}")
    return 0


def handle_validate(args: argparse.Namespace) -> int:
    try:
        result = validate_manifest_bundle(args.run_dir)
    except ManifestValidationError as exc:
        print(f"[ERROR] manifest validation failed: {args.run_dir.resolve()}")
        for error in exc.errors:
            print(f"[ERROR] {error}")
        return 1

    print(f"[OK] manifest validated: {args.run_dir.resolve()}")
    print(f"[OK] bundle_id: {result.bundle_id}")
    print(f"[OK] artifacts: {result.artifact_count}")
    print(f"[OK] exports: {result.export_count}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)
