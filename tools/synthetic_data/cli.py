from __future__ import annotations

import argparse
from pathlib import Path

from .generator import generate_db_seed_run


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


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)
