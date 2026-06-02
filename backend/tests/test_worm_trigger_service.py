from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from database import connection
from database import worm_triggers


class RecordingConnection:
    def __init__(self):
        self.statements = []

    def execute(self, statement):
        self.statements.append(str(statement))


class RecordingBegin:
    def __init__(self, recorder):
        self.recorder = recorder

    def __enter__(self):
        return self.recorder

    def __exit__(self, exc_type, exc, traceback):
        return False


class RecordingEngine:
    def __init__(self):
        self.connection = RecordingConnection()

    def begin(self):
        return RecordingBegin(self.connection)


def test_install_worm_triggers_installs_submissions_activity_and_audit_trail_triggers():
    engine = RecordingEngine()

    worm_triggers.install_worm_triggers(engine)

    statements = engine.connection.statements
    assert any("DROP TRIGGER IF EXISTS before_submission_update" in statement for statement in statements)
    assert any("DROP TRIGGER IF EXISTS before_submission_delete" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_submissions_block_update" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_submissions_block_delete" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_activity_block_update" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_activity_block_delete" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_audit_block_update" in statement for statement in statements)
    assert any("CREATE TRIGGER trg_audit_block_delete" in statement for statement in statements)


def test_init_triggers_warns_and_returns_false_by_default(monkeypatch):
    def fail_install(engine):
        raise RuntimeError("trigger install failed")

    monkeypatch.setattr(connection, "install_worm_triggers", fail_install)

    assert connection.init_triggers() is False


def test_init_triggers_can_fail_closed(monkeypatch):
    def fail_install(engine):
        raise RuntimeError("trigger install failed")

    monkeypatch.setattr(connection, "install_worm_triggers", fail_install)

    with pytest.raises(RuntimeError, match="trigger install failed"):
        connection.init_triggers(fail_on_error=True)


def drop_worm_trigger_test_objects(conn):
    for trigger in worm_triggers.WORM_TRIGGERS:
        for trigger_name in (*trigger.legacy_names, trigger.name):
            conn.execute(text(f"DROP TRIGGER IF EXISTS {trigger_name};"))
    conn.execute(text("DROP TABLE IF EXISTS audit_trail;"))
    conn.execute(text("DROP TABLE IF EXISTS activity_data;"))
    conn.execute(text("DROP TABLE IF EXISTS submissions;"))


def assert_worm_violation(statement, engine):
    with pytest.raises(DBAPIError) as exc_info:
        with engine.begin() as conn:
            conn.execute(text(statement))

    assert "WORM violation" in str(exc_info.value)


def test_mysql_worm_triggers_block_accepted_submission_activity_and_audit_trail_mutations():
    mysql_url = os.getenv("WORM_TRIGGER_MYSQL_URL")
    if not mysql_url:
        pytest.skip("Set WORM_TRIGGER_MYSQL_URL to run the MySQL WORM trigger integration test.")

    database_name = make_url(mysql_url).database or ""
    if "test" not in database_name.lower():
        pytest.skip("WORM_TRIGGER_MYSQL_URL database name must contain 'test'.")

    engine = create_engine(mysql_url)
    try:
        with engine.begin() as conn:
            drop_worm_trigger_test_objects(conn)
            conn.execute(
                text(
                    """
                    CREATE TABLE submissions (
                        sub_id INT PRIMARY KEY,
                        workflow_status VARCHAR(20) NOT NULL
                    );
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE activity_data (
                        act_id INT PRIMARY KEY AUTO_INCREMENT,
                        sub_id INT NOT NULL,
                        raw_input VARCHAR(100) NULL
                    );
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE TABLE audit_trail (
                        trail_id INT PRIMARY KEY AUTO_INCREMENT,
                        sub_id INT NOT NULL,
                        payload_hash_sha256 VARCHAR(64) NULL
                    );
                    """
                )
            )
            conn.execute(text("INSERT INTO submissions (sub_id, workflow_status) VALUES (1, 'ACCEPTED');"))
            conn.execute(text("INSERT INTO activity_data (sub_id, raw_input) VALUES (1, 'before');"))
            conn.execute(text("INSERT INTO audit_trail (sub_id, payload_hash_sha256) VALUES (1, 'abc');"))

        worm_triggers.install_worm_triggers(engine)
        worm_triggers.install_worm_triggers(engine)

        assert_worm_violation("UPDATE submissions SET workflow_status = 'PENDING' WHERE sub_id = 1;", engine)
        assert_worm_violation("DELETE FROM submissions WHERE sub_id = 1;", engine)
        assert_worm_violation("UPDATE activity_data SET raw_input = 'after' WHERE sub_id = 1;", engine)
        assert_worm_violation("DELETE FROM activity_data WHERE sub_id = 1;", engine)
        assert_worm_violation("UPDATE audit_trail SET payload_hash_sha256 = 'def' WHERE sub_id = 1;", engine)
        assert_worm_violation("DELETE FROM audit_trail WHERE sub_id = 1;", engine)
    finally:
        try:
            with engine.begin() as conn:
                drop_worm_trigger_test_objects(conn)
        finally:
            engine.dispose()
