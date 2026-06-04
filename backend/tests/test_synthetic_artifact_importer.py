from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from database.models import ActivityData, Company, Submission, SyntheticImportBatch, ValidationLog
from services.synthetic_artifact_importer import import_synthetic_artifact_bundle, resolve_db_seed_artifact_paths


def test_import_synthetic_artifact_bundle_validates_manifest_before_seed_import():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        submissions_jsonl = run_dir / "artifacts" / "db_seed" / "submissions.jsonl"
        submissions_jsonl.write_text('{"sub_id":9999}\n', encoding="utf-8", newline="\n")
        session = make_session()

        with pytest.raises(ValueError, match="sha256 mismatch"):
            import_synthetic_artifact_bundle(session, run_dir)

        assert session.query(Submission).count() == 0
        assert session.query(ActivityData).count() == 0
        assert session.query(ValidationLog).count() == 0
        audit = session.query(SyntheticImportBatch).filter_by(bundle_id="review_smoke_seed_1").one()
        assert audit.import_status == "FAILED"
        assert audit.import_policy == "replace_bundle"
        assert audit.row_counts == {}
        assert "sha256 mismatch" in audit.error_summary


def test_import_synthetic_artifact_bundle_imports_db_seed_and_returns_audit_context():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        session = make_session()

        result = import_synthetic_artifact_bundle(session, run_dir)

        assert result.bundle_id == "review_smoke_seed_1"
        assert result.manifest_hash
        assert result.import_policy == "replace_bundle"
        assert result.import_status == "IMPORTED"
        assert result.record_counts["companies"] == 3
        assert result.record_counts["submissions"] == 6
        assert result.validated_artifact_count == 7
        assert result.imported_at is not None
        assert result.audit_record == {
            "bundle_id": "review_smoke_seed_1",
            "manifest_hash": result.manifest_hash,
            "import_policy": "replace_bundle",
            "import_status": "IMPORTED",
            "imported_at": result.imported_at.isoformat(),
            "row_counts": result.record_counts,
            "error_summary": None,
        }
        assert session.query(Company).filter_by(company_id=9001).one().company_name == "LG Energy Solution Synthetic"
        audit = session.query(SyntheticImportBatch).filter_by(bundle_id="review_smoke_seed_1").one()
        assert audit.manifest_hash == result.manifest_hash
        assert audit.import_policy == "replace_bundle"
        assert audit.import_status == "IMPORTED"
        assert audit.row_counts == result.record_counts
        assert audit.error_summary is None
        assert audit.imported_at == result.imported_at


def test_import_synthetic_artifact_bundle_uses_manifest_jsonl_artifacts_without_csv_seed_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        manifest_path = run_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        custom_submissions_path = run_dir / "artifacts" / "db_seed" / "custom_submissions.jsonl"
        (run_dir / "artifacts" / "db_seed" / "submissions.jsonl").rename(custom_submissions_path)
        for artifact in manifest["artifacts"]:
            if artifact["artifact_id"] == "submissions":
                artifact["path"] = "artifacts/db_seed/custom_submissions.jsonl"
                break
        manifest["exports"] = []
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        for path in (run_dir / "exports" / "db_seed").glob("*.csv"):
            path.unlink()
        session = make_session()

        result = import_synthetic_artifact_bundle(session, run_dir)

        assert result.record_counts["submissions"] == 6
        assert session.query(Submission).filter_by(sub_id=9003).one().synthetic_bundle_id == "review_smoke_seed_1"
        audit = session.query(SyntheticImportBatch).filter_by(bundle_id="review_smoke_seed_1").one()
        assert audit.import_status == "IMPORTED"
        assert audit.row_counts == result.record_counts


def test_import_synthetic_artifact_bundle_upserts_audit_row_for_same_bundle():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        session = make_session()

        first = import_synthetic_artifact_bundle(session, run_dir)
        second = import_synthetic_artifact_bundle(session, run_dir)

        assert first.manifest_hash == second.manifest_hash
        assert session.query(SyntheticImportBatch).count() == 1
        audit = session.query(SyntheticImportBatch).filter_by(bundle_id="review_smoke_seed_1").one()
        assert audit.row_counts == second.record_counts
        assert audit.imported_at == second.imported_at


def test_import_synthetic_artifact_bundle_rejects_missing_required_db_seed_artifact():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        manifest_path = run_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["artifacts"] = [
            artifact for artifact in manifest["artifacts"] if artifact["artifact_id"] != "submissions"
        ]
        manifest["exports"] = [
            export for export in manifest.get("exports", []) if export["source_artifact_id"] != "submissions"
        ]
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        session = make_session()

        with pytest.raises(ValueError, match="missing required db_seed artifacts"):
            import_synthetic_artifact_bundle(session, run_dir)

        assert session.query(Submission).count() == 0
        audit = session.query(SyntheticImportBatch).filter_by(bundle_id="review_smoke_seed_1").one()
        assert audit.import_status == "FAILED"
        assert audit.row_counts == {}
        assert "missing required db_seed artifacts: submissions" in audit.error_summary


def test_resolve_db_seed_artifact_paths_returns_manifest_jsonl_paths():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))

        paths = resolve_db_seed_artifact_paths(manifest=manifest, run_dir=run_dir)

        assert sorted(paths) == [
            "activity_data",
            "companies",
            "products",
            "sites",
            "submissions",
            "validation_logs",
        ]
        assert paths["submissions"] == run_dir / "artifacts" / "db_seed" / "submissions.jsonl"
        assert paths["validation_logs"] == run_dir / "artifacts" / "db_seed" / "validation_logs.jsonl"
        assert all(path.exists() for path in paths.values())


def test_resolve_db_seed_artifact_paths_uses_manifest_declared_paths():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        custom_path = run_dir / "artifacts" / "db_seed" / "custom_submissions.jsonl"
        (run_dir / "artifacts" / "db_seed" / "submissions.jsonl").rename(custom_path)
        for artifact in manifest["artifacts"]:
            if artifact["artifact_id"] == "submissions":
                artifact["path"] = "artifacts/db_seed/custom_submissions.jsonl"
                break

        paths = resolve_db_seed_artifact_paths(manifest=manifest, run_dir=run_dir)

        assert paths["submissions"] == custom_path


def test_resolve_db_seed_artifact_paths_rejects_non_jsonl_seed_artifact():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        for artifact in manifest["artifacts"]:
            if artifact["artifact_id"] == "submissions":
                artifact["format"] = "csv"
                artifact["path"] = "exports/db_seed/submissions.csv"
                break

        with pytest.raises(ValueError, match="db_seed artifact must be jsonl: submissions"):
            resolve_db_seed_artifact_paths(manifest=manifest, run_dir=run_dir)


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def generate_seed_run(tmpdir: Path) -> Path:
    from tools.synthetic_data.generator import generate_db_seed_run

    run_dir = tmpdir / "review_smoke_seed_1"
    generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="review_smoke")
    return run_dir
