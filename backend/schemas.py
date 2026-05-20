from pydantic import BaseModel
from typing import List, Optional

# PCF 계산 요청 스키마
class PCFCalculateRequest(BaseModel):
    rawInputMaterial: str
    totalFactoryPower: float
    targetLineOutput: float
    totalFactoryOutput: float
    lineRetentionTime: float
    allocationMethod: str

# PCF 제출 건 조회 응답 스키마
class SubmissionResponse(BaseModel):
    sub_id: int
    workflow_status: str
    dqr_level: str
    total_tco2eq: float

    class Config:
        from_attributes = True # SQLAlchemy 모델 호환 설정
