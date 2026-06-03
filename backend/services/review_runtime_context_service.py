from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from database.models import SubmissionAnalysisQueueLink, ValidationLog


@dataclass(frozen=True)
class ReviewRuntimeLink:
    sub_id: int | None
    synthetic_bundle_id: str
    analysis_run_id: str
    queue_item_id: str
    initial_result_id: str | None = None
    activity_id: int | None = None
    field_path: str | None = None
    legacy_validation_log_id: int | None = None
    source: str = "validation_log_bridge"


@dataclass(frozen=True)
class LegacyReviewItemContext:
    review_item_id: int
    sub_id: int | None
    link: ReviewRuntimeLink | None


class ReviewRuntimeContextService:
    @staticmethod
    def list_links_for_submission(db: Session, submission_id: int) -> list[ReviewRuntimeLink]:
        direct_links = (
            db.query(SubmissionAnalysisQueueLink)
            .filter(SubmissionAnalysisQueueLink.sub_id == submission_id)
            .order_by(SubmissionAnalysisQueueLink.link_id)
            .all()
        )
        if direct_links:
            return [link_from_submission_analysis_queue_link(row) for row in direct_links]

        logs = (
            db.query(ValidationLog)
            .filter(
                ValidationLog.sub_id == submission_id,
                ValidationLog.synthetic_bundle_id.isnot(None),
                ValidationLog.analysis_run_id.isnot(None),
                ValidationLog.queue_item_id.isnot(None),
            )
            .order_by(ValidationLog.log_id)
            .all()
        )

        links: list[ReviewRuntimeLink] = []
        seen_queue_items: set[tuple[str, str, str]] = set()
        for log in logs:
            link = link_from_validation_log(log)
            if link is None:
                continue
            key = (link.synthetic_bundle_id, link.analysis_run_id, link.queue_item_id)
            if key in seen_queue_items:
                continue
            seen_queue_items.add(key)
            links.append(link)

        return links

    @staticmethod
    def get_legacy_review_item_context(
        db: Session,
        review_item_id: int,
    ) -> LegacyReviewItemContext | None:
        log = db.query(ValidationLog).filter(ValidationLog.log_id == review_item_id).first()
        if log is None:
            return None
        direct_link = direct_link_for_validation_log(db, log)
        return LegacyReviewItemContext(
            review_item_id=log.log_id,
            sub_id=log.sub_id,
            link=direct_link or link_from_validation_log(log),
        )


def direct_link_for_validation_log(db: Session, log: ValidationLog) -> ReviewRuntimeLink | None:
    if not log.sub_id or not log.synthetic_bundle_id or not log.analysis_run_id or not log.queue_item_id:
        return None
    row = (
        db.query(SubmissionAnalysisQueueLink)
        .filter(
            SubmissionAnalysisQueueLink.sub_id == log.sub_id,
            SubmissionAnalysisQueueLink.synthetic_bundle_id == log.synthetic_bundle_id,
            SubmissionAnalysisQueueLink.analysis_run_id == log.analysis_run_id,
            SubmissionAnalysisQueueLink.queue_item_id == log.queue_item_id,
        )
        .order_by(SubmissionAnalysisQueueLink.link_id)
        .first()
    )
    if row is None:
        return None
    return link_from_submission_analysis_queue_link(row, legacy_validation_log_id=log.log_id)


def link_from_submission_analysis_queue_link(
    row: SubmissionAnalysisQueueLink,
    *,
    legacy_validation_log_id: int | None = None,
) -> ReviewRuntimeLink:
    return ReviewRuntimeLink(
        sub_id=row.sub_id,
        synthetic_bundle_id=row.synthetic_bundle_id,
        analysis_run_id=row.analysis_run_id,
        queue_item_id=row.queue_item_id,
        initial_result_id=row.initial_result_id,
        activity_id=row.act_id,
        field_path=row.field_path,
        legacy_validation_log_id=legacy_validation_log_id,
        source=row.source,
    )


def link_from_validation_log(log: ValidationLog) -> ReviewRuntimeLink | None:
    if not log.synthetic_bundle_id or not log.analysis_run_id or not log.queue_item_id:
        return None
    return ReviewRuntimeLink(
        sub_id=log.sub_id,
        synthetic_bundle_id=str(log.synthetic_bundle_id),
        analysis_run_id=str(log.analysis_run_id),
        queue_item_id=str(log.queue_item_id),
        legacy_validation_log_id=log.log_id,
    )
