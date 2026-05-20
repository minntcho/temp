from fastapi import HTTPException

# 2-Track 정규화 유의어 사전
MATERIAL_SYNONYMS = {
    "알미늄 판넬": "Aluminum Sheet",
    "알루미늄": "Aluminum Sheet"
}

def normalize_material_name(raw_name: str) -> str:
    """자재명 정규화 로직 (유의어 사전 활용)"""
    return MATERIAL_SYNONYMS.get(raw_name, raw_name)

def calculate_pcf_emissions(data: dict) -> float:
    """
    ISO 14067 기반 물리적 할당(Physical Allocation) 연산 엔진
    """
    # 1. 차단 규칙 (Rule-DB): ECONOMIC 방식 금지
    if data.get('allocationMethod', '').upper() == "ECONOMIC":
        raise HTTPException(
            status_code=400, 
            detail="Rule-DB Error: ALLOC-001 - 단순 매출 비중 일괄 할당 방식은 허용되지 않습니다."
        )

    # 2. 물리 할당 연산 로직
    # 중량 비율 = 라인 생산량 / 공장 전체 생산량
    weight_ratio = data['targetLineOutput'] / data['totalFactoryOutput']
    
    # 시간 보정치 = 라인 체류 시간(Hour) / 24시간
    time_correction = data['lineRetentionTime'] / 24
    
    # 할당 전력 = 공장 전체 전력(MWh) * 중량 비율 * 시간 보정치
    allocated_power = data['totalFactoryPower'] * weight_ratio * time_correction
    
    # 최종 배출량(tCO2eq) = 할당 전력 * 한국 전력 배출계수(0.4500)
    # 실제 비즈니스에서는 배출계수 DB에서 조회하도록 확장 가능
    EMISSION_FACTOR_KR = 0.4500
    total_tco2eq = allocated_power * EMISSION_FACTOR_KR
    
    return round(total_tco2eq, 4)
