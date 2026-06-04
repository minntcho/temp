from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
for import_root in (BACKEND_ROOT, REPO_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from database.connection import SessionLocal
from services.synthetic_artifact_importer import import_synthetic_artifact_bundle


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Import a synthetic artifact bundle using manifest JSONL db_seed artifacts.",
    )
    parser.add_argument("--run-dir", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    db = SessionLocal()
    try:
        result = import_synthetic_artifact_bundle(db, args.run_dir)
    finally:
        db.close()

    print(f"[OK] imported synthetic artifact bundle: {result.bundle_id}")
    print(f"[OK] import_status: {result.import_status}")
    print(f"[OK] import_policy: {result.import_policy}")
    print(f"[OK] manifest_hash: {result.manifest_hash}")
    for key, count in sorted(result.record_counts.items()):
        print(f"[OK] {key}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
