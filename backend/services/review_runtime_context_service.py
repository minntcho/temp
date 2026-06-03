from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from database.models import ValidationLog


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
        return LegacyReviewItemContext(
            review_item_id=log.log_id,
            sub_id=log.sub_id,
            link=link_from_validation_log(log),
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
