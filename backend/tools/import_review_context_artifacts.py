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
from services.review_context_artifact_importer import import_review_context_artifact_bundle


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Import synthetic review context JSONL artifacts into the configured backend database.",
    )
    parser.add_argument("--run-dir", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    db = SessionLocal()
    try:
        result = import_review_context_artifact_bundle(db, args.run_dir)
    finally:
        db.close()

    print(f"[OK] imported review context artifact bundle: {result.bundle_id}")
    print(f"[OK] validated_artifacts: {result.validated_artifact_count}")
    for key, count in sorted(result.record_counts.items()):
        print(f"[OK] {key}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
