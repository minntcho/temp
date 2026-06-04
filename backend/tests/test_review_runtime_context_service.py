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
from database.models import ActivityData, Submission, SubmissionAnalysisQueueLink, ValidationLog
from services.review_runtime_context_service import ReviewRuntimeContextService


def test_review_runtime_context_lists_unique_legacy_validation_log_links():
    session = make_session()
    submission = Submission(company_id=101, reporting_month="2026-06", workflow_status="SUBMITTED")
    session.add(submission)
    session.flush()
    first = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="material",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
    )
    duplicate = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="material duplicate",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
    )
    second = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="power",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0002",
    )
    unlinked = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="legacy",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
    )
    session.add_all([first, duplicate, second, unlinked])
    session.commit()

    links = ReviewRuntimeContextService.list_links_for_submission(session, submission.sub_id)

    assert [(link.analysis_run_id, link.queue_item_id) for link in links] == [
        ("AR-0001", "RQ-0001"),
        ("AR-0001", "RQ-0002"),
    ]
    assert {link.synthetic_bundle_id for link in links} == {"pcf_runtime"}
    assert {link.sub_id for link in links} == {submission.sub_id}
    assert [link.legacy_validation_log_id for link in links] == [first.log_id, second.log_id]
    assert {link.source for link in links} == {"validation_log_bridge"}


def test_review_runtime_context_prefers_direct_submission_analysis_links():
    session = make_session()
    submission = Submission(company_id=101, reporting_month="2026-06", workflow_status="SUBMITTED")
    session.add(submission)
    session.flush()
    activity = ActivityData(sub_id=submission.sub_id, raw_input="material")
    session.add(activity)
    session.flush()
    direct_link = SubmissionAnalysisQueueLink(
        sub_id=submission.sub_id,
        act_id=activity.act_id,
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        initial_result_id="IAR-0001",
        queue_item_id="RQ-0001",
        field_path="activity_data.raw_input",
        source="pcf_runtime",
        created_at="2026-06-01T10:00:00",
    )
    stale_legacy_link = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="material",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-STALE",
    )
    session.add_all([direct_link, stale_legacy_link])
    session.commit()

    links = ReviewRuntimeContextService.list_links_for_submission(session, submission.sub_id)

    assert len(links) == 1
    assert links[0].analysis_run_id == "AR-0001"
    assert links[0].queue_item_id == "RQ-0001"
    assert links[0].initial_result_id == "IAR-0001"
    assert links[0].activity_id == activity.act_id
    assert links[0].field_path == "activity_data.raw_input"
    assert links[0].legacy_validation_log_id is None
    assert links[0].source == "pcf_runtime"


def test_review_runtime_context_enriches_direct_links_with_matching_legacy_ids():
    session = make_session()
    submission = Submission(company_id=101, reporting_month="2026-06", workflow_status="SUBMITTED")
    session.add(submission)
    session.flush()
    activity = ActivityData(sub_id=submission.sub_id, raw_input="material")
    session.add(activity)
    session.flush()
    first_log = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="material",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
    )
    duplicate_log = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="material duplicate",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
    )
    unlinked_log = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="legacy",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
    )
    direct_link = SubmissionAnalysisQueueLink(
        sub_id=submission.sub_id,
        act_id=activity.act_id,
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        initial_result_id="IAR-0001",
        queue_item_id="RQ-0001",
        field_path="activity_data.raw_input",
        source="pcf_runtime",
        created_at="2026-06-01T10:00:00",
    )
    session.add_all([first_log, duplicate_log, unlinked_log, direct_link])
    session.commit()

    links = ReviewRuntimeContextService.list_links_for_submission(session, submission.sub_id)
    legacy_review_item_ids = ReviewRuntimeContextService.list_legacy_review_item_ids_for_submission(
        session,
        submission.sub_id,
    )

    assert len(links) == 1
    assert links[0].queue_item_id == "RQ-0001"
    assert links[0].legacy_validation_log_id == first_log.log_id
    assert legacy_review_item_ids == [first_log.log_id, duplicate_log.log_id, unlinked_log.log_id]


def test_review_runtime_context_lists_all_runtime_links_per_submission():
    session = make_session()
    direct_submission = Submission(
        company_id=101,
        reporting_month="2026-06",
        workflow_status="SUBMITTED",
    )
    legacy_submission = Submission(
        company_id=102,
        reporting_month="2026-06",
        workflow_status="SUBMITTED",
    )
    session.add_all([direct_submission, legacy_submission])
    session.flush()
    activity = ActivityData(sub_id=direct_submission.sub_id, raw_input="material")
    session.add(activity)
    session.flush()
    direct_link = SubmissionAnalysisQueueLink(
        sub_id=direct_submission.sub_id,
        act_id=activity.act_id,
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        initial_result_id="IAR-0001",
        queue_item_id="RQ-0001",
        field_path="activity_data.raw_input",
        source="pcf_runtime",
        created_at="2026-06-01T10:00:00",
    )
    legacy_link = ValidationLog(
        sub_id=legacy_submission.sub_id,
        raw_input="material",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
    )
    session.add_all([direct_link, legacy_link])
    session.commit()

    links = ReviewRuntimeContextService.list_all_runtime_links(session)

    assert [(link.sub_id, link.queue_item_id) for link in links] == [
        (direct_submission.sub_id, "RQ-0001"),
        (legacy_submission.sub_id, "RQ-0001"),
    ]
    assert links[0].source == "pcf_runtime"
    assert links[1].source == "validation_log_bridge"


def test_review_runtime_context_resolves_legacy_review_item_link_context():
    session = make_session()
    submission = Submission(company_id=101, reporting_month="2026-06", workflow_status="SUBMITTED")
    session.add(submission)
    session.flush()
    linked = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="material",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
    )
    unlinked = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="legacy",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
    )
    session.add_all([linked, unlinked])
    session.commit()

    linked_context = ReviewRuntimeContextService.get_legacy_review_item_context(session, linked.log_id)
    unlinked_context = ReviewRuntimeContextService.get_legacy_review_item_context(session, unlinked.log_id)
    missing_context = ReviewRuntimeContextService.get_legacy_review_item_context(session, 9999)

    assert linked_context is not None
    assert linked_context.review_item_id == linked.log_id
    assert linked_context.sub_id == submission.sub_id
    assert linked_context.link is not None
    assert linked_context.link.queue_item_id == "RQ-0001"
    assert linked_context.link.legacy_validation_log_id == linked.log_id

    assert unlinked_context is not None
    assert unlinked_context.review_item_id == unlinked.log_id
    assert unlinked_context.sub_id == submission.sub_id
    assert unlinked_context.link is None

    assert missing_context is None


def test_review_runtime_context_enriches_legacy_review_item_with_direct_link():
    session = make_session()
    submission = Submission(company_id=101, reporting_month="2026-06", workflow_status="SUBMITTED")
    session.add(submission)
    session.flush()
    activity = ActivityData(sub_id=submission.sub_id, raw_input="material")
    session.add(activity)
    session.flush()
    validation_log = ValidationLog(
        sub_id=submission.sub_id,
        raw_input="material",
        ai_suggestion="review",
        rfi_template_draft="{}",
        status="OPEN",
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        queue_item_id="RQ-0001",
    )
    direct_link = SubmissionAnalysisQueueLink(
        sub_id=submission.sub_id,
        act_id=activity.act_id,
        synthetic_bundle_id="pcf_runtime",
        analysis_run_id="AR-0001",
        initial_result_id="IAR-0001",
        queue_item_id="RQ-0001",
        field_path="activity_data.raw_input",
        source="pcf_runtime",
        created_at="2026-06-01T10:00:00",
    )
    session.add_all([validation_log, direct_link])
    session.commit()

    context = ReviewRuntimeContextService.get_legacy_review_item_context(session, validation_log.log_id)

    assert context is not None
    assert context.link is not None
    assert context.link.queue_item_id == "RQ-0001"
    assert context.link.initial_result_id == "IAR-0001"
    assert context.link.activity_id == activity.act_id
    assert context.link.legacy_validation_log_id == validation_log.log_id
    assert context.link.source == "pcf_runtime"


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()
