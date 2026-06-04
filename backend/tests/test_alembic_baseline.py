from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from services import schema_bootstrap_service as service


REPO_ROOT = Path(__file__).resolve().parents[2]


def test_alembic_upgrade_head_creates_runtime_authority_tables(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'baseline.db'}"
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option(
        "script_location",
        str(REPO_ROOT / "backend" / "alembic"),
    )
    config.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(config, "head")

    engine = create_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        x_resolution_columns = {
            column["name"]
            for column in inspector.get_columns("x_resolution_tasks")
        }
        applied_result_columns = {
            column["name"]
            for column in inspector.get_columns("analysis_applied_results")
        }
        decision_receipt_columns = {
            column["name"]
            for column in inspector.get_columns("decision_receipts")
        }
    finally:
        engine.dispose()

    assert {
        "analysis_runs",
        "analysis_review_events",
        "analysis_applied_results",
        "submission_analysis_queue_links",
        "accepted_emissions",
        "rollup_snapshots",
        "rollup_snapshot_items",
    }.issubset(tables)
    assert {
        "input_snapshot_schema_version",
        "input_snapshot_json",
        "input_snapshot_hash_sha256",
    }.issubset(x_resolution_columns)
    assert "review_event_id" in applied_result_columns
    assert {"policy_bundle_hash", "action_gate_hash"}.issubset(decision_receipt_columns)
    assert "audit_logs" not in tables


def test_backend_local_alembic_config_creates_runtime_authority_tables(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'backend-local-baseline.db'}"
    config = service.build_alembic_config(app_root=REPO_ROOT / "backend")
    config.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(config, "head")

    engine = create_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        x_resolution_columns = {
            column["name"]
            for column in inspector.get_columns("x_resolution_tasks")
        }
        applied_result_columns = {
            column["name"]
            for column in inspector.get_columns("analysis_applied_results")
        }
        decision_receipt_columns = {
            column["name"]
            for column in inspector.get_columns("decision_receipts")
        }
    finally:
        engine.dispose()

    assert {
        "analysis_runs",
        "analysis_review_events",
        "analysis_applied_results",
        "submission_analysis_queue_links",
        "accepted_emissions",
        "rollup_snapshots",
        "rollup_snapshot_items",
    }.issubset(tables)
    assert {
        "input_snapshot_schema_version",
        "input_snapshot_json",
        "input_snapshot_hash_sha256",
    }.issubset(x_resolution_columns)
    assert "review_event_id" in applied_result_columns
    assert {"policy_bundle_hash", "action_gate_hash"}.issubset(decision_receipt_columns)
    assert "audit_logs" not in tables
