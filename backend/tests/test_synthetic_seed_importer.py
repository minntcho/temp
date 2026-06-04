from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.connection import Base
from database.models import ActivityData, Company, Product, Site, Submission, ValidationLog
from services.review_queue_projection_service import ReviewQueueProjectionService
from services.review_queue_service import ReviewQueueService
from services.synthetic_artifact_importer import resolve_db_seed_artifact_paths
from services.synthetic_seed_importer import import_synthetic_seed_artifacts, import_synthetic_seed_run

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_import_synthetic_seed_run_loads_db_seed_contract():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        session = make_session()

        result = import_synthetic_seed_run(session, run_dir)

        assert result.run_id == "review_smoke_seed_1"
        assert result.record_counts["companies"] == 3
        assert result.record_counts["submissions"] == 6
        assert result.record_counts["validation_logs"] == 6

        company = session.query(Company).filter_by(company_id=9001).one()
        site = session.query(Site).filter_by(site_id=9002).one()
        product = session.query(Product).filter_by(product_id=9002).one()
        assert company.company_name == "LG Energy Solution Synthetic"
        assert site.site_name == "Gumi Module Plant 003"
        assert product.product_name == "Aluminum Panel Synthetic"
        assert_bundle_lineage(company, site, product, expected_bundle_id="review_smoke_seed_1")

        submission = session.query(Submission).filter_by(sub_id=9003).one()
        assert submission.workflow_status == "SUBMITTED"
        assert submission.rfi_reason == "신규 소재 증빙 필요"

        activity = session.query(ActivityData).filter_by(act_id=9004).one()
        assert activity.sub_id == 9004
        assert activity.raw_input == "Aluminum Sheet"
        assert activity.total_power == 12000

        log = session.query(ValidationLog).filter_by(log_id=9003).one()
        assert log.raw_input == "高导热复合片"
        assert log.status == "OPEN"
        assert_bundle_lineage(submission, activity, log, expected_bundle_id="review_smoke_seed_1")
        payload = json.loads(log.rfi_template_draft)
        assert payload["decision"] == "evidence_required"

        review_item = ReviewQueueProjectionService.legacy_flat_from_validation_log(log)
        assert review_item["decision"] == "evidence_required"
        assert review_item["field_path"] == "activity_data.raw_input"


def test_import_synthetic_seed_run_is_idempotent_for_same_run():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        session = make_session()

        first = import_synthetic_seed_run(session, run_dir)
        second = import_synthetic_seed_run(session, run_dir)

        assert first.record_counts == second.record_counts
        assert session.query(Company).count() == 3
        assert session.query(Submission).count() == 6
        assert session.query(ActivityData).count() == 6
        assert session.query(ValidationLog).count() == 6


def test_import_synthetic_seed_run_accepts_legacy_db_seed_csv_paths():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        legacy_seed_dir = run_dir / "db_seed"
        legacy_seed_dir.mkdir()
        for path in (run_dir / "exports" / "db_seed").glob("*.csv"):
            path.rename(legacy_seed_dir / path.name)
        session = make_session()

        result = import_synthetic_seed_run(session, run_dir)

        assert result.record_counts["companies"] == 3
        assert session.query(ValidationLog).count() == 6


def test_import_synthetic_seed_run_rejects_non_synthetic_ids():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        companies_path = run_dir / "exports" / "db_seed" / "companies.csv"
        companies_path.write_text(
            companies_path.read_text(encoding="utf-8").replace("9001,", "1,", 1),
            encoding="utf-8",
        )
        session = make_session()

        try:
            import_synthetic_seed_run(session, run_dir)
        except ValueError as exc:
            assert "synthetic id" in str(exc)
        else:
            raise AssertionError("Expected importer to reject non-synthetic ids")


def test_import_synthetic_seed_artifacts_loads_manifest_jsonl_without_csv_seed_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = generate_seed_run(Path(tmpdir))
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        artifact_paths = resolve_db_seed_artifact_paths(manifest=manifest, run_dir=run_dir)
        for path in (run_dir / "exports" / "db_seed").glob("*.csv"):
            path.unlink()
        session = make_session()

        result = import_synthetic_seed_artifacts(session, run_dir, artifact_paths)

        assert result.run_id == "review_smoke_seed_1"
        assert result.record_counts["companies"] == 3
        assert result.record_counts["submissions"] == 6
        assert result.record_counts["validation_logs"] == 6
        company = session.query(Company).filter_by(company_id=9001).one()
        submission = session.query(Submission).filter_by(sub_id=9003).one()
        activity = session.query(ActivityData).filter_by(act_id=9004).one()
        log = session.query(ValidationLog).filter_by(log_id=9003).one()
        assert_bundle_lineage(company, submission, activity, log, expected_bundle_id="review_smoke_seed_1")
        assert activity.total_power == 12000
        assert json.loads(log.rfi_template_draft)["decision"] == "evidence_required"


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def assert_bundle_lineage(*records, expected_bundle_id: str) -> None:
    for record in records:
        assert getattr(record, "synthetic_bundle_id", None) == expected_bundle_id


def generate_seed_run(tmpdir: Path) -> Path:
    from tools.synthetic_data.generator import generate_db_seed_run

    run_dir = tmpdir / "review_smoke_seed_1"
    generate_db_seed_run(out_dir=run_dir, seed=1, profile_name="review_smoke")
    return run_dir
