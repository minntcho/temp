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
from database.models import ActivityData, AnalysisReviewEvent, Submission
from services.analysis_db_service import AnalysisDbReadService
from services.analysis_runtime_service import AnalysisRuntimeService
from services.governance_service import GovernanceService
from services.review_queue_service import ReviewQueueService


def test_approve_submission_records_analysis_review_events_for_linked_validation_logs():
    session = make_session()
    submission = create_pcf_runtime_submission(session)

    GovernanceService.approve_submission(
        session,
        submission.sub_id,
        reviewer_id="buyer-admin@local",
    )

    events = session.query(AnalysisReviewEvent).order_by(AnalysisReviewEvent.review_event_id).all()
    assert [event.review_event_id for event in events] == ["REV-0001", "REV-0002"]
    assert {event.synthetic_bundle_id for event in events} == {"pcf_runtime"}
    assert {event.analysis_run_id for event in events} == {"AR-0001"}
    assert {event.queue_item_id for event in events} == {"RQ-0001", "RQ-0002"}
    assert {event.reviewer_id for event in events} == {"buyer-admin@local"}
    assert {event.action for event in events} == {"APPROVE_SUBMISSION"}
    assert {event.review_status for event in events} == {"HUMAN_CONFIRMED"}
    assert {event.resolution_status for event in events} == {"RESOLVED"}
    assert {event.review_reason for event in events} == {"submission_approved"}

    service = AnalysisDbReadService(session, bundle_id="pcf_runtime")
    queue_items = service.list_review_queue_items("AR-0001")
    assert {item["review_status"] for item in queue_items} == {"HUMAN_CONFIRMED"}
    assert {item["resolution_status"] for item in queue_items} == {"RESOLVED"}


def test_reject_submission_records_rfi_review_events_for_linked_validation_logs():
    session = make_session()
    submission = create_pcf_runtime_submission(session)

    GovernanceService.reject_submission(
        session,
        submission.sub_id,
        "Need supplier evidence",
        reviewer_id="buyer-admin@local",
    )

    events = session.query(AnalysisReviewEvent).order_by(AnalysisReviewEvent.review_event_id).all()
    assert [event.review_event_id for event in events] == ["REV-0001", "REV-0002"]
    assert {event.synthetic_bundle_id for event in events} == {"pcf_runtime"}
    assert {event.analysis_run_id for event in events} == {"AR-0001"}
    assert {event.queue_item_id for event in events} == {"RQ-0001", "RQ-0002"}
    assert {event.reviewer_id for event in events} == {"buyer-admin@local"}
    assert {event.action for event in events} == {"REJECT_SUBMISSION"}
    assert {event.review_status for event in events} == {"NEEDS_EVIDENCE"}
    assert {event.resolution_status for event in events} == {"RFI_PENDING"}
    assert {event.review_reason for event in events} == {"Need supplier evidence"}

    service = AnalysisDbReadService(session, bundle_id="pcf_runtime")
    queue_items = service.list_review_queue_items("AR-0001")
    assert {item["review_status"] for item in queue_items} == {"NEEDS_EVIDENCE"}
    assert {item["resolution_status"] for item in queue_items} == {"RFI_PENDING"}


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
