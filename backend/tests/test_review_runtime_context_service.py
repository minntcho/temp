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
from database.models import Submission, ValidationLog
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


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()
