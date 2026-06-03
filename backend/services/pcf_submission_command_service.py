from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from database.models import ActivityData, Submission
from services.ai_service import AIService
from services.analysis_runtime_service import AnalysisRuntimeService
from services.pcf_service import PCFService
from services.review_queue_service import ReviewQueueService
from services.ruledb_service import RuleDBService
from services.x_resolution_service import XResolutionService


class PcfSubmissionConflict(ValueError):
    pass


class PcfSubmissionPolicyError(ValueError):
    pass


class PcfSubmissionCommandService:
    @staticmethod
    def submit(
        db: Session,
        *,
        payload: dict[str, Any],
        current_user: Any,
    ) -> dict[str, Any]:
        reporting_month = payload.get("reporting_month")
        target_status = payload.get("target_status", "SUBMITTED")

        existing_sub = (
            db.query(Submission)
            .filter(
                Submission.company_id == current_user.company_id,
                Submission.reporting_month == reporting_month,
            )
            .first()
        )

        if existing_sub and existing_sub.workflow_status in ["SUBMITTED", "ACCEPTED"]:
            raise PcfSubmissionConflict(
                f"{reporting_month} 데이터는 이미 {existing_sub.workflow_status} 상태이므로 수정할 수 없습니다."
            )

        if not RuleDBService.validate_submission_policy(payload):
            raise PcfSubmissionPolicyError("Rule-DB 정책 위반")

        normalized_name, rfi_draft = AIService.normalize_material(payload.get("rawInputMaterial"))
        tco2_result, factor_snapshot = PCFService.calculate_pcf_emissions(payload)

        final_status = target_status
        if target_status == "SUBMITTED" and not normalized_name:
            final_status = "RFI_REQUESTED"

        if existing_sub:
            new_submission = existing_sub
            new_submission.total_tco2eq = tco2_result
            new_submission.workflow_status = final_status
            new_submission.rfi_reason = rfi_draft if final_status == "RFI_REQUESTED" else None
            new_submission.factor_snapshot = factor_snapshot
        else:
            new_submission = Submission(
                company_id=current_user.company_id,
                reporting_month=reporting_month,
                workflow_status=final_status,
                rfi_reason=rfi_draft if final_status == "RFI_REQUESTED" else None,
                total_tco2eq=tco2_result,
                factor_snapshot=factor_snapshot,
            )
            db.add(new_submission)

        db.flush()

        new_activity = ActivityData(
            sub_id=new_submission.sub_id,
            raw_input=payload.get("rawInputMaterial"),
            normalized_material=normalized_name if normalized_name else "UNKNOWN",
            raw_input_data=payload.get("targetLineOutput"),
            total_power=payload.get("totalFactoryPower"),
        )
        db.add(new_activity)
        db.flush()

        review_items = ReviewQueueService.build_mock_review_items(payload)
        analysis_run = AnalysisRuntimeService.create_for_pcf_submission(
            db,
            submission=new_submission,
            activity=new_activity,
            payload=payload,
            review_items=review_items,
        )
        validation_logs = ReviewQueueService.create_review_logs(
            db,
            new_submission.sub_id,
            review_items=review_items,
        )
        db.flush()
        XResolutionService.create_material_tasks_for_review_items(
            db,
            review_items,
            validation_logs=validation_logs,
        )
        db.commit()

        return {
            "sub_id": new_submission.sub_id,
            "analysis_run_id": analysis_run.analysis_run_id,
            "workflow_status": new_submission.workflow_status,
            "total_tco2eq": tco2_result,
            "validation_status": "SUCCESS" if normalized_name else "FAIL",
            "rfi_template": rfi_draft,
        }
