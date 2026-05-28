from datetime import datetime
from sqlalchemy.orm import Session
from database.models import Submission, Product, Company

class ProxyService:
    @staticmethod
    def run_proxy_allocation(db: Session):
        """
        [데이터 Proxy 적용 스케줄러]
        마감 기한이 지났으나 제출되지 않은 건에 대해 Proxy EF를 적용하여 강제 생성함.
        """
        now = datetime.utcnow()
        
        # 1. 마감 기한이 지났고, 제출된 적이 없는 제품/협력사 조합 탐색
        # (단순화를 위해 모든 제품에 대해 마감기한 체크 로직 적용)
        overdue_products = db.query(Product).join(Submission).filter(
            Submission.deadline < now,
            Submission.workflow_status == "DRAFT"
        ).all()

        for product in overdue_products:
            # 해당 제품의 누락된 제출 건 조회
            submission = db.query(Submission).filter(
                Submission.product_id == product.product_id,
                Submission.workflow_status == "DRAFT"
            ).first()
            
            if submission:
                # 2. Proxy EF 적용 (기획서 원칙: 질량 기반 자동 할당 계수)
                # 예: 업계 평균 배출량(Proxy)을 1.5로 가정
                PROXY_EF_VALUE = 1.5000 
                
                submission.total_tco2eq = PROXY_EF_VALUE
                submission.workflow_status = "ACCEPTED" # Proxy 데이터는 자동 승인 처리
                submission.is_proxy = True
                
        db.commit()
        return len(overdue_products)
