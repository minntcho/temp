from sqlalchemy.orm import Session
from database.models import Product, ProductStructure, Submission

class RollupService:
    LEGACY_ROLLUP_AUTHORITY = {
        "rollup_authority": "legacy_fallback",
        "rollup_source": "legacy_submission_total_tco2eq",
        "rollup_source_filter": "Submission.workflow_status == ACCEPTED",
        "target_authority": "AcceptedEmission",
    }

    @staticmethod
    def calculate_legacy_submission_rollup(db: Session, product_id: int) -> dict[str, float | int | str]:
        return {
            "product_id": product_id,
            "total_rollup_tco2eq": RollupService.calculate_rollup(db, product_id),
            **RollupService.LEGACY_ROLLUP_AUTHORITY,
        }

    @staticmethod
    def calculate_rollup(db: Session, product_id: int) -> float:
        """
        [계층형 롤업 엔진]
        BOM을 재귀적으로 탐색하여 하위 Tier의 PCF 값을 상위 제품에 합산함.
        """
        # 1. 해당 제품의 자체 배출량 조회 (가장 최근 승인된 제출 건 기준)
        own_submission = db.query(Submission).filter(
            Submission.product_id == product_id,
            Submission.workflow_status == "ACCEPTED"
        ).order_by(Submission.sub_id.desc()).first()
        
        own_emissions = own_submission.total_tco2eq if own_submission else 0.0
        
        # 2. 자식 부품(BOM) 조회
        child_structures = db.query(ProductStructure).filter(
            ProductStructure.parent_product_id == product_id
        ).all()
        
        total_rollup_emissions = own_emissions
        
        # 3. 재귀적 탐색 및 합산
        for struct in child_structures:
            child_emissions = RollupService.calculate_rollup(db, struct.child_product_id)
            total_rollup_emissions += (child_emissions * struct.quantity)
            
        return round(total_rollup_emissions, 4)
