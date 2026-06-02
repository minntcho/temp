from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Engine


@dataclass(frozen=True)
class WormTrigger:
    name: str
    legacy_names: tuple[str, ...]
    create_sql: str


WORM_TRIGGERS: tuple[WormTrigger, ...] = (
    WormTrigger(
        name="trg_submissions_block_update",
        legacy_names=("before_submission_update",),
        create_sql="""
CREATE TRIGGER trg_submissions_block_update
BEFORE UPDATE ON submissions
FOR EACH ROW
BEGIN
    IF OLD.workflow_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: ACCEPTED submission cannot be modified.';
    END IF;
END
""",
    ),
    WormTrigger(
        name="trg_submissions_block_delete",
        legacy_names=("before_submission_delete",),
        create_sql="""
CREATE TRIGGER trg_submissions_block_delete
BEFORE DELETE ON submissions
FOR EACH ROW
BEGIN
    IF OLD.workflow_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: ACCEPTED submission cannot be deleted.';
    END IF;
END
""",
    ),
    WormTrigger(
        name="trg_activity_block_update",
        legacy_names=(),
        create_sql="""
CREATE TRIGGER trg_activity_block_update
BEFORE UPDATE ON activity_data
FOR EACH ROW
BEGIN
    DECLARE parent_status VARCHAR(20);
    SELECT workflow_status INTO parent_status
        FROM submissions WHERE sub_id = OLD.sub_id;
    IF parent_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: activity_data of ACCEPTED submission is immutable.';
    END IF;
END
""",
    ),
    WormTrigger(
        name="trg_activity_block_delete",
        legacy_names=(),
        create_sql="""
CREATE TRIGGER trg_activity_block_delete
BEFORE DELETE ON activity_data
FOR EACH ROW
BEGIN
    DECLARE parent_status VARCHAR(20);
    SELECT workflow_status INTO parent_status
        FROM submissions WHERE sub_id = OLD.sub_id;
    IF parent_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: activity_data of ACCEPTED submission cannot be deleted.';
    END IF;
END
""",
    ),
    WormTrigger(
        name="trg_audit_block_update",
        legacy_names=(),
        create_sql="""
CREATE TRIGGER trg_audit_block_update
BEFORE UPDATE ON audit_trail
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'WORM violation: audit_trail records are append-only.';
END
""",
    ),
    WormTrigger(
        name="trg_audit_block_delete",
        legacy_names=(),
        create_sql="""
CREATE TRIGGER trg_audit_block_delete
BEFORE DELETE ON audit_trail
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'WORM violation: audit_trail records cannot be deleted.';
END
""",
    ),
)


def install_worm_triggers(engine: Engine) -> None:
    with engine.begin() as conn:
        for trigger in WORM_TRIGGERS:
            for trigger_name in (*trigger.legacy_names, trigger.name):
                conn.execute(text(f"DROP TRIGGER IF EXISTS {trigger_name};"))
            conn.execute(text(trigger.create_sql))
