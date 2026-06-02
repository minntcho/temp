from __future__ import annotations

import os
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.exc import OperationalError

from database.connection import Base, engine, init_triggers


SCHEMA_BOOTSTRAP_MODE_ENV = "SCHEMA_BOOTSTRAP_MODE"
DEFAULT_SCHEMA_BOOTSTRAP_MODE = "migrations"


def normalize_schema_bootstrap_mode(mode: str | None) -> str:
    normalized = (mode or DEFAULT_SCHEMA_BOOTSTRAP_MODE).strip().lower()
    if normalized == "migration":
        return "migrations"
    if normalized in {"legacy", "migrations", "skip"}:
        return normalized
    raise ValueError(f"Unsupported schema bootstrap mode: {mode}")


def get_schema_bootstrap_mode() -> str:
    return normalize_schema_bootstrap_mode(os.getenv(SCHEMA_BOOTSTRAP_MODE_ENV))


def run_legacy_schema_bootstrap() -> None:
    Base.metadata.create_all(bind=engine)
    from services.seeder import sync_schema

    sync_schema()


def get_backend_app_root(current_file: Path | None = None) -> Path:
    service_file = Path(__file__).resolve() if current_file is None else Path(current_file)
    return service_file.parents[1]


def build_alembic_config(*, app_root: Path | None = None) -> Config:
    root = (app_root or get_backend_app_root()).resolve()
    config_path = root / "alembic.ini"
    config = Config(str(config_path))
    config.set_main_option("script_location", str(root / "alembic"))
    config.set_main_option("prepend_sys_path", str(root))
    return config


def run_alembic_upgrade_head() -> None:
    command.upgrade(build_alembic_config(), "head")


def run_schema_bootstrap(
    *,
    mode: str | None = None,
    retries: int = 5,
    retry_delay_seconds: int = 5,
) -> bool:
    selected_mode = normalize_schema_bootstrap_mode(mode) if mode is not None else get_schema_bootstrap_mode()
    if selected_mode == "skip":
        print("[INFO] Schema bootstrap skipped by SCHEMA_BOOTSTRAP_MODE=skip.")
        return True

    attempts_remaining = retries
    while attempts_remaining > 0:
        try:
            if selected_mode == "legacy":
                run_legacy_schema_bootstrap()
            elif selected_mode == "migrations":
                run_alembic_upgrade_head()

            init_triggers(fail_on_error=selected_mode == "migrations")
            print(f"[INFO] Schema bootstrap completed with mode={selected_mode}.")
            return True
        except OperationalError as exc:
            attempts_remaining -= 1
            if attempts_remaining == 0:
                break
            attempt_number = retries - attempts_remaining
            print(
                "[WARN] Database not ready yet... "
                f"retrying ({attempt_number}/{retries}). Error: {exc}"
            )
            time.sleep(retry_delay_seconds)

    print("[ERROR] Database schema bootstrap failed after multiple retries. Service might be unstable.")
    return False
