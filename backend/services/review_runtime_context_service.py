from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from database.models import ValidationLog


@dataclass(frozen=True)
class ReviewRuntimeLink:
    sub_id: int
    synthetic_bundle_id: str
    analysis_run_id: str
    queue_item_id: str
    initial_result_id: str | None = None
    activity_id: int | None = None
    field_path: str | None = None
    legacy_validation_log_id: int | None = None
    source: str = "validation_log_bridge"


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
            key = (
                str(log.synthetic_bundle_id),
                str(log.analysis_run_id),
                str(log.queue_item_id),
            )
            if key in seen_queue_items:
                continue
            seen_queue_items.add(key)
            links.append(
                ReviewRuntimeLink(
                    sub_id=int(log.sub_id),
                    synthetic_bundle_id=key[0],
                    analysis_run_id=key[1],
                    queue_item_id=key[2],
                    legacy_validation_log_id=log.log_id,
                )
            )

        return links
