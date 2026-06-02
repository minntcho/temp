from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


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
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert {
        "analysis_runs",
        "analysis_review_events",
        "analysis_applied_results",
        "accepted_emissions",
        "rollup_snapshots",
        "rollup_snapshot_items",
    }.issubset(tables)
