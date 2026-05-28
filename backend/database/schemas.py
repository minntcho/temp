from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

# 활동 데이터 응답 스키마
class ActivityResponse(BaseModel):
    act_id: int
    raw_input: str
    normalized_material: str
    raw_input_data: Optional[float] = None # 민감 정보
    total_power: Optional[float] = None    # 민감 정보

    class Config:
        from_attributes = True

# PCF 계산 요청 스키마
class PCFCalculateRequest(BaseModel):
    reporting_month: str # "YYYY-MM"
    rawInputMaterial: str
    totalFactoryPower: float
    targetLineOutput: float
    totalFactoryOutput: float
    lineRetentionTime: float
    allocationMethod: str

# PCF 제출 건 조회 응답 스키마 (EDC 마스킹 적용)
class SubmissionResponse(BaseModel):
    sub_id: int
    reporting_month: str
    workflow_status: str
    rfi_reason: Optional[str] = None
    dqr_level: str
    total_tco2eq: float
    is_proxy: bool
    factor_snapshot: Optional[Dict[str, Any]] = None
    activities: List[ActivityResponse]

    class Config:
        from_attributes = True

    @classmethod
    def from_orm_with_masking(cls, obj, tier_level: int):
        """
        [EDC 마스킹 적용] 
        원청사(Tier 0)가 조회 시 하위 협력사의 민감 공정 데이터를 마스킹함.
        """
        response = cls.from_orm(obj)
        if tier_level == 0:
            for act in response.activities:
                act.raw_input_data = 0.0 # 마스킹
                act.total_power = 0.0    # 마스킹
        return response
