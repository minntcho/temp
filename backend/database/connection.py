import os
import re
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base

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

# DB 세션 의존성
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_triggers():
    """
    [WORM 2차 방어선] MySQL 트리거를 생성하여 ACCEPTED 상태의 데이터 수정을 원천 차단.
    """
    trigger_sql_update = """
    CREATE TRIGGER IF NOT EXISTS before_submission_update
    BEFORE UPDATE ON submissions
    FOR EACH ROW
    BEGIN
        IF OLD.workflow_status = 'ACCEPTED' THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM Compliance: ACCEPTED records cannot be modified or deleted';
        END IF;
    END;
    """
    
    trigger_sql_delete = """
    CREATE TRIGGER IF NOT EXISTS before_submission_delete
    BEFORE DELETE ON submissions
    FOR EACH ROW
    BEGIN
        IF OLD.workflow_status = 'ACCEPTED' THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM Compliance: ACCEPTED records cannot be modified or deleted';
        END IF;
    END;
    """
    
    with engine.begin() as conn:
        try:
            conn.execute(text("DROP TRIGGER IF EXISTS before_submission_update;"))
            conn.execute(text("DROP TRIGGER IF EXISTS before_submission_delete;"))
            conn.execute(text(trigger_sql_update))
            conn.execute(text(trigger_sql_delete))
            print("[INFO] WORM Triggers initialized.")
        except Exception as e:
            print(f"[ERROR] Trigger initialization failed: {e}")
