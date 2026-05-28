-- ============================================================
-- [WORM 2차 방어선] ACCEPTED 데이터 및 audit_trail 무결성 트리거
-- ------------------------------------------------------------
-- 앱 레벨 방어막(routes/pcf.py)을 우회한 직접 SQL 공격까지 차단함.
-- ============================================================

-- 1) submissions: ACCEPTED 건의 핵심 필드 UPDATE 차단
DROP TRIGGER IF EXISTS trg_submissions_block_update;
CREATE TRIGGER trg_submissions_block_update
BEFORE UPDATE ON submissions
FOR EACH ROW
BEGIN
    IF OLD.workflow_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: ACCEPTED submission cannot be modified.';
    END IF;
END;

-- 2) submissions: ACCEPTED 건 DELETE 차단
DROP TRIGGER IF EXISTS trg_submissions_block_delete;
CREATE TRIGGER trg_submissions_block_delete
BEFORE DELETE ON submissions
FOR EACH ROW
BEGIN
    IF OLD.workflow_status = 'ACCEPTED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'WORM violation: ACCEPTED submission cannot be deleted.';
    END IF;
END;

-- 3) activity_data: 연결된 submission이 ACCEPTED이면 UPDATE 차단
DROP TRIGGER IF EXISTS trg_activity_block_update;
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
END;

-- 4) activity_data: 연결된 submission이 ACCEPTED이면 DELETE 차단
DROP TRIGGER IF EXISTS trg_activity_block_delete;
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
END;

-- 5) audit_trail: WORM이므로 모든 UPDATE 전면 차단
DROP TRIGGER IF EXISTS trg_audit_block_update;
CREATE TRIGGER trg_audit_block_update
BEFORE UPDATE ON audit_trail
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'WORM violation: audit_trail records are append-only.';
END;

-- 6) audit_trail: WORM이므로 모든 DELETE 전면 차단
DROP TRIGGER IF EXISTS trg_audit_block_delete;
CREATE TRIGGER trg_audit_block_delete
BEFORE DELETE ON audit_trail
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'WORM violation: audit_trail records cannot be deleted.';
END;
