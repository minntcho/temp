from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from database.connection import get_db
from database.models import Submission, ActivityData, User, ValidationLog, Product
from database import schemas
from services.pcf_service import PCFService
from services.ai_service import AIService
from services.ruledb_service import RuleDBService
from services.rollup_service import RollupService
from services.review_queue_service import ReviewQueueService
from services.analysis_runtime_service import AnalysisRuntimeService
from services.x_resolution_service import XResolutionService
from routes.auth import get_current_user, TierChecker

router = APIRouter(prefix="/api/pcf", tags=["PCF Calculation"])

@router.post("/calculate")
def calculate_pcf(
    request: dict, # Pydantic 모델 대신 dict로 유연하게 수신 (또는 스키마 업데이트)
    db: Session = Depends(get_db),
    current_user: User = Depends(TierChecker(allowed_tiers=[1, 2]))
):
    reporting_month = request.get('reporting_month')
    target_status = request.get('target_status', 'SUBMITTED') # 기본값은 SUBMITTED

    # [거버넌스]: 해당 월에 이미 제출/승인된 데이터가 있는지 확인 (Internal Mutex Lock)
    existing_sub = db.query(Submission).filter(
        Submission.company_id == current_user.company_id,
        Submission.reporting_month == reporting_month
    ).first()

    if existing_sub and existing_sub.workflow_status in ["SUBMITTED", "ACCEPTED"]:
        raise HTTPException(
            status_code=400, 
            detail=f"{reporting_month} 데이터는 이미 {existing_sub.workflow_status} 상태이므로 수정할 수 없습니다."
        )

    if not RuleDBService.validate_submission_policy(request):
        raise HTTPException(status_code=400, detail="Rule-DB 정책 위반")

    normalized_name, rfi_draft = AIService.normalize_material(request.get('rawInputMaterial'))
    tco2_result, factor_snapshot = PCFService.calculate_pcf_emissions(request)

    # 상태 결정 로직: 사용자가 제출을 눌렀더라도 정규화 실패 시 RFI_REQUESTED로 강제 전환 가능
    # 단, target_status가 DRAFT라면 그대로 DRAFT 유지
    final_status = target_status
    if target_status == 'SUBMITTED' and not normalized_name:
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
            factor_snapshot=factor_snapshot
        )
        db.add(new_submission)
    
    db.flush()
    
    # 활동 데이터 기록
    new_activity = ActivityData(
        sub_id=new_submission.sub_id,
        raw_input=request.get('rawInputMaterial'),
        normalized_material=normalized_name if normalized_name else "UNKNOWN",
        raw_input_data=100.0, 
        total_power=request.get('totalFactoryPower')
    )
    db.add(new_activity)
    db.flush()
    review_items = ReviewQueueService.build_mock_review_items(request)
    analysis_run = AnalysisRuntimeService.create_for_pcf_submission(
        db,
        submission=new_submission,
        activity=new_activity,
        payload=request,
        review_items=review_items,
    )
    validation_logs = ReviewQueueService.create_review_logs(
        db,
        new_submission.sub_id,
        review_items=review_items,
    )
    db.flush()
    XResolutionService.create_material_tasks_for_validation_logs(db, validation_logs)
    db.commit()
    
    return {
        "status": "success", 
        "data": {
            "sub_id": new_submission.sub_id,
            "analysis_run_id": analysis_run.analysis_run_id,
            "workflow_status": new_submission.workflow_status,
            "total_tco2eq": tco2_result,
            "validation_status": "SUCCESS" if normalized_name else "FAIL",
            "rfi_template": rfi_draft
        }
    }

@router.get("/status/{month}")
def get_monthly_status(
    month: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """특정 월의 제출 상태를 조회 (프론트엔드 Lock 결정용)"""
    submission = db.query(Submission).filter(
        Submission.company_id == current_user.company_id,
        Submission.reporting_month == month
    ).first()
    
    if not submission:
        return {"status": "NOT_STARTED"}
    
    return {
        "status": submission.workflow_status,
        "sub_id": submission.sub_id,
        "rfi_reason": submission.rfi_reason
    }

@router.get("/dashboard", response_model=List[schemas.SubmissionResponse])
def get_pcf_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    [EDC 인터셉터 적용] 사용자 권한에 따라 민감 데이터 마스킹 처리된 대시보드 조회
    """
    submissions = db.query(Submission).all()
    # Pydantic class method를 호출하여 마스킹 수행
    return [schemas.SubmissionResponse.from_orm_with_masking(s, current_user.company.tier_level) for s in submissions]

@router.get("/rollup/{product_id}")
def get_product_rollup(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    계층형 롤업 엔진을 통해 제품의 최종 탄소 발자국 계산
    """
    total_pcf = RollupService.calculate_rollup(db, product_id)
    return {
        "product_id": product_id,
        "total_rollup_tco2eq": total_pcf
    }
