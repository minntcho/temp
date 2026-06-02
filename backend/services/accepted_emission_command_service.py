from __future__ import annotations

from sqlalchemy.orm import Session

from database.models import AcceptedEmission, Submission
from services.accepted_emission_eligibility_service import AcceptedEmissionEligibilityService


class AcceptedEmissionPromotionError(ValueError):
    pass


class AcceptedEmissionCommandService:
    @staticmethod
    def create_for_submission(
        db: Session,
        submission_id: int,
        *,
        accepted_by: str,
        accepted_at: str,
    ) -> dict[str, int | float | str | dict[str, int | bool | str]]:
        try:
            submission = db.query(Submission).filter(Submission.sub_id == submission_id).first()
            if submission is None:
                raise KeyError(f"submission not found: {submission_id}")

            existing = (
                db.query(AcceptedEmission)
                .filter(AcceptedEmission.sub_id == submission_id)
                .first()
            )
            if existing is not None:
                raise AcceptedEmissionPromotionError(
                    f"submission {submission_id} already has accepted emission {existing.accepted_emission_id}"
                )

            eligibility = AcceptedEmissionEligibilityService.evaluate_submission(db, submission_id)
            if not eligibility["eligible"]:
                raise AcceptedEmissionPromotionError(str(eligibility["reason"]))

            accepted_emission = AcceptedEmission(
                accepted_emission_id=AcceptedEmissionCommandService._next_id(db),
                sub_id=submission.sub_id,
                product_id=submission.product_id,
                company_id=submission.company_id,
                reporting_month=submission.reporting_month,
                value_tco2eq=submission.total_tco2eq or 0.0,
                value_source=str(eligibility["candidate_value_source"]),
                source_authority=str(eligibility["source_authority"]),
                accepted_by=accepted_by,
                accepted_at=accepted_at,
                acceptance_basis={
                    "eligibility_reason": eligibility["reason"],
                    "reviewed_queue_item_count": eligibility["reviewed_queue_item_count"],
                    "applied_result_count": eligibility["applied_result_count"],
                    "target_authority": eligibility["target_authority"],
                },
                lifecycle_status="CREATED",
                version=1,
            )
            db.add(accepted_emission)
            db.commit()
            db.refresh(accepted_emission)
            return accepted_emission_to_dict(accepted_emission)
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def _next_id(db: Session) -> str:
        max_sequence = 0
        for row in db.query(AcceptedEmission).all():
            value = str(row.accepted_emission_id)
            if value.startswith("AE-") and value.removeprefix("AE-").isdigit():
                max_sequence = max(max_sequence, int(value.removeprefix("AE-")))
        return f"AE-{max_sequence + 1:04d}"


def accepted_emission_to_dict(row: AcceptedEmission) -> dict[str, int | float | str | dict[str, int | bool | str]]:
    return {
        "accepted_emission_id": row.accepted_emission_id,
        "sub_id": row.sub_id,
        "product_id": row.product_id,
        "company_id": row.company_id,
        "reporting_month": row.reporting_month,
        "value_tco2eq": row.value_tco2eq,
        "value_source": row.value_source,
        "source_authority": row.source_authority,
        "accepted_by": row.accepted_by,
        "accepted_at": row.accepted_at,
        "acceptance_basis": row.acceptance_basis,
        "lifecycle_status": row.lifecycle_status,
        "version": row.version,
    }
