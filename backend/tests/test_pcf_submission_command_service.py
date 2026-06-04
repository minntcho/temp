from __future__ import annotations

import re
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from database.models import (
    ActivityData,
    AnalysisRun,
    Submission,
    SubmissionAnalysisQueueLink,
    ValidationLog,
    XResolutionTask,
)
from services.pcf_submission_command_service import PcfSubmissionCommandService
from services.review_queue_projection_service import ReviewQueueProjectionService


def test_pcf_submission_command_service_creates_submission_runtime_bridge_and_x_task():
    session = make_session()

    result = PcfSubmissionCommandService.submit(
        session,
        payload={
            "reporting_month": "2026-06",
            "rawInputMaterial": "mystery laminate",
            "totalFactoryPower": 12000,
            "totalFactoryOutput": 1000,
            "targetLineOutput": 100,
            "lineRetentionTime": 24,
            "allocationMethod": "PHYSICAL_MASS",
        },
        current_user=fake_supplier_user(),
    )

    assert_runtime_id(result["analysis_run_id"], "AR")
    assert result["workflow_status"] == "RFI_REQUESTED"
    assert result["validation_status"] == "FAIL"
    assert session.query(Submission).count() == 1
    assert session.query(ActivityData).count() == 1
    analysis_run = session.query(AnalysisRun).one()
    assert analysis_run.analysis_run_id == result["analysis_run_id"]
    assert session.query(SubmissionAnalysisQueueLink).count() == 2
    assert session.query(ValidationLog).count() == 2
    assert session.query(XResolutionTask).count() == 1


def test_pcf_submission_command_service_creates_x_task_without_bridge_projection(monkeypatch):
    session = make_session()

    def fail_legacy_flat_from_validation_log(*args, **kwargs):
        raise AssertionError("PCF runtime X-resolution creation must use review items directly")

    monkeypatch.setattr(
        ReviewQueueProjectionService,
        "legacy_flat_from_validation_log",
        fail_legacy_flat_from_validation_log,
    )

    PcfSubmissionCommandService.submit(
        session,
        payload={
            "reporting_month": "2026-08",
            "rawInputMaterial": "mystery laminate",
            "totalFactoryPower": 12000,
            "totalFactoryOutput": 1000,
            "targetLineOutput": 100,
            "lineRetentionTime": 24,
            "allocationMethod": "PHYSICAL_MASS",
        },
        current_user=fake_supplier_user(),
    )

    task = session.query(XResolutionTask).one()
    assert task.raw_value == "mystery laminate"
    assert task.validation_log_id is not None
    assert task.input_snapshot_hash_sha256 is not None


def test_pcf_submission_command_service_records_target_line_output_as_raw_input_data():
    session = make_session()

    PcfSubmissionCommandService.submit(
        session,
        payload={
            "reporting_month": "2026-07",
            "rawInputMaterial": "mystery laminate",
            "totalFactoryPower": 12000,
            "totalFactoryOutput": 1000,
            "targetLineOutput": 275,
            "lineRetentionTime": 24,
            "allocationMethod": "PHYSICAL_MASS",
        },
        current_user=fake_supplier_user(),
    )

    activity = session.query(ActivityData).one()
    assert activity.raw_input_data == 275


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def assert_runtime_id(value: str, prefix: str) -> None:
    assert re.fullmatch(rf"{prefix}-[0-9a-f]{{16}}", value)


def fake_supplier_user():
    class Company:
        tier_level = 1

    class User:
        company_id = 101
        company = Company()

    return User()
