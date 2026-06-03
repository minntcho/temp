from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from database.connection import Base
from database.models import ActivityData, Submission, SubmissionAnalysisQueueLink
from services.accepted_emission_eligibility_service import AcceptedEmissionEligibilityService
from services.analysis_review_command_service import AnalysisReviewCommandService, ReviewEventCommand
from services.analysis_runtime_service import AnalysisRuntimeService
from services.governance_service import GovernanceService
from services.review_queue_service import ReviewQueueService


def test_approved_runtime_submission_is_eligible_for_accepted_emission_candidate():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )

    result = AcceptedEmissionEligibilityService.evaluate_submission(session, submission.sub_id)

    assert result["eligible"] is True
    assert result["reason"] == "eligible_for_accepted_emission"
    assert result["submission_id"] == submission.sub_id
    assert result["target_authority"] == "AcceptedEmission"
    assert result["source_authority"] == "AnalysisReviewEvent+AnalysisAppliedResult"
    assert result["candidate_value_source"] == "legacy_submission_total_tco2eq"
    assert result["reviewed_queue_item_count"] == 2
    assert result["applied_result_count"] == 2


def test_accepted_submission_without_review_trace_is_not_eligible_for_accepted_emission():
    session = make_session()
    submission = Submission(
        company_id=101,
        reporting_month="2026-06",
        workflow_status="ACCEPTED",
        total_tco2eq=42.0,
    )
    session.add(submission)
    session.commit()

    result = AcceptedEmissionEligibilityService.evaluate_submission(session, submission.sub_id)

    assert result["eligible"] is False
    assert result["reason"] == "missing_analysis_review_trace"
    assert result["target_authority"] == "AcceptedEmission"
    assert result["candidate_value_source"] == "legacy_submission_total_tco2eq"


def test_rejected_runtime_submission_is_not_eligible_without_applied_results():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    GovernanceService.reject_submission(
        session,
        submission.sub_id,
        "Need supplier evidence",
        reviewer_id="buyer-admin@local",
    )

    result = AcceptedEmissionEligibilityService.evaluate_submission(session, submission.sub_id)

    assert result["eligible"] is False
    assert result["reason"] == "submission_not_accepted"
    assert result["reviewed_queue_item_count"] == 2
    assert result["applied_result_count"] == 0


def test_resolved_review_events_without_applied_results_are_not_eligible():
    session = make_session()
    submission = create_pcf_runtime_submission(session)
    links = (
        session.query(SubmissionAnalysisQueueLink)
        .filter(SubmissionAnalysisQueueLink.sub_id == submission.sub_id)
        .order_by(SubmissionAnalysisQueueLink.link_id)
        .all()
    )
    for link in links:
        AnalysisReviewCommandService(session, bundle_id="pcf_runtime").append_review_event(
            link.analysis_run_id,
            link.queue_item_id,
            ReviewEventCommand(
                reviewer_id="buyer-admin@local",
                action="APPROVE_SUBMISSION",
                review_status="HUMAN_CONFIRMED",
                resolution_status="RESOLVED",
                review_reason="submission_approved",
                created_at="2026-06-01T10:00:00",
            ),
        )
    submission.workflow_status = "ACCEPTED"
    session.commit()

    result = AcceptedEmissionEligibilityService.evaluate_submission(session, submission.sub_id)

    assert result["eligible"] is False
    assert result["reason"] == "missing_applied_results"
    assert result["reviewed_queue_item_count"] == 2
    assert result["applied_result_count"] == 0


def create_pcf_runtime_submission(session):
    payload = {
        "reporting_month": "2026-06",
        "rawInputMaterial": "mystery laminate",
        "totalFactoryPower": 12000,
    }
    submission = Submission(
        company_id=101,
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
