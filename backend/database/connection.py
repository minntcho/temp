import os
import re
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from database.worm_triggers import install_worm_triggers

load_dotenv()

DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "esg_schema")

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_triggers(*, fail_on_error: bool = False) -> bool:
    """
    Install WORM trigger defense for accepted submissions, accepted activity rows,
    and audit trail append-only records.
    """
    try:
        install_worm_triggers(engine)
        print("[INFO] WORM triggers initialized.")
        return True
    except Exception as exc:
        print(f"[ERROR] Trigger initialization failed: {exc}")
        if fail_on_error:
            raise
        return False
