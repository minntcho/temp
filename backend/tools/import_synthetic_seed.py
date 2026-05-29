from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database.connection import SessionLocal
from services.synthetic_seed_importer import import_synthetic_seed_run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Import a synthetic DB seed run into the configured backend database.",
    )
    parser.add_argument("--run-dir", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    db = SessionLocal()
    try:
        result = import_synthetic_seed_run(db, args.run_dir)
    finally:
        db.close()

    print(f"[OK] imported synthetic seed run: {result.run_id}")
    for key, count in sorted(result.record_counts.items()):
        print(f"[OK] {key}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
