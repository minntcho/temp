from typing import Dict, Any

class RuleDBService:
    @staticmethod
    def validate_submission_policy(data: Dict[str, Any]) -> bool:
        """
        제출된 데이터가 Rule-DB의 정책(예: 할당 방식 제한)을 준수하는지 검증.
        """
        # Rule-DB: 경제적 할당(ECONOMIC) 방식은 배터리 공급망 PCF 가이드라인에서 금지됨.
        if data.get('allocationMethod', '').upper() == "ECONOMIC":
            return False
        
        # 추가적인 검증 규칙들을 이곳에 정의
        return True
