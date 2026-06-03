from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from database.models import AcceptedEmission, ActivityData, Submission
from services.accepted_emission_command_service import (
    AcceptedEmissionCommandService,
    AcceptedEmissionPromotionError,
)
from services.analysis_runtime_service import AnalysisRuntimeService
from services.governance_service import GovernanceService
from services.review_queue_service import ReviewQueueService


def test_creates_accepted_emission_from_eligible_runtime_submission():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )

    result = AcceptedEmissionCommandService.create_for_submission(
        session,
        submission.sub_id,
        accepted_by="buyer-admin@local",
        accepted_at="2026-06-01T11:00:00",
    )

    assert_runtime_id(result["accepted_emission_id"], "AE")
    assert result["sub_id"] == submission.sub_id
    assert result["product_id"] == submission.product_id
    assert result["reporting_month"] == "2026-06"
    assert result["value_tco2eq"] == 42.0
    assert result["value_source"] == "legacy_submission_total_tco2eq"
    assert result["source_authority"] == "AnalysisReviewEvent+AnalysisAppliedResult"
    assert result["lifecycle_status"] == "CREATED"

    row = session.query(AcceptedEmission).one()
    assert row.accepted_emission_id == result["accepted_emission_id"]
    assert row.sub_id == submission.sub_id
    assert row.value_tco2eq == 42.0
    assert row.accepted_by == "buyer-admin@local"
    assert row.accepted_at == "2026-06-01T11:00:00"
    assert row.acceptance_basis["eligibility_reason"] == "eligible_for_accepted_emission"
    assert row.acceptance_basis["reviewed_queue_item_count"] == 2
    assert row.acceptance_basis["applied_result_count"] == 2


def test_rejects_accepted_emission_creation_without_review_trace():
    session = make_session()
    submission = Submission(
        company_id=101,
        reporting_month="2026-06",
        workflow_status="ACCEPTED",
        total_tco2eq=42.0,
    )
    session.add(submission)
    session.commit()

    with pytest.raises(AcceptedEmissionPromotionError, match="missing_analysis_review_trace"):
        AcceptedEmissionCommandService.create_for_submission(
            session,
            submission.sub_id,
            accepted_by="buyer-admin@local",
            accepted_at="2026-06-01T11:00:00",
        )

    assert session.query(AcceptedEmission).count() == 0


def test_rejects_duplicate_accepted_emission_for_same_submission():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )
    AcceptedEmissionCommandService.create_for_submission(
        session,
        submission.sub_id,
        accepted_by="buyer-admin@local",
        accepted_at="2026-06-01T11:00:00",
    )

    with pytest.raises(AcceptedEmissionPromotionError, match="already has accepted emission"):
        AcceptedEmissionCommandService.create_for_submission(
            session,
            submission.sub_id,
            accepted_by="buyer-admin@local",
            accepted_at="2026-06-01T11:05:00",
        )

    assert session.query(AcceptedEmission).count() == 1


def create_pcf_runtime_submission(session):
    payload = {
        "reporting_month": "2026-06",
        "rawInputMaterial": "mystery laminate",
        "totalFactoryPower": 12000,
    }
    submission = Submission(
        company_id=101,
        product_id=501,
        reporting_month="2026-06",
        workflow_status="SUBMITTED",
        total_tco2eq=42.0,
    )
    session.add(submission)
    session.flush()

    activity = ActivityData(
        sub_id=submission.sub_id,
        raw_input=payload["rawInputMaterial"],
        normalized_material="UNKNOWN",
        raw_input_data=100.0,
        total_power=payload["totalFactoryPower"],
    )
    session.add(activity)
    session.flush()

    review_items = ReviewQueueService.build_mock_review_items(payload)
    AnalysisRuntimeService.create_for_pcf_submission(
        session,
        submission=submission,
        activity=activity,
        payload=payload,
        review_items=review_items,
    )
    ReviewQueueService.create_review_logs(
        session,
        submission.sub_id,
        review_items=review_items,
    )
    session.commit()
    session.refresh(submission)
    return submission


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
