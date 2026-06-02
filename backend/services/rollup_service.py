from sqlalchemy.orm import Session

from database.models import AcceptedEmission, ProductStructure


class RollupService:
    ACCEPTED_EMISSION_ROLLUP_AUTHORITY = {
        "rollup_authority": "accepted_emission",
        "rollup_source": "accepted_emissions",
        "rollup_source_filter": "AcceptedEmission.lifecycle_status == CREATED",
        "target_authority": "RollupSnapshot",
    }

    @staticmethod
    def calculate_accepted_emission_rollup(db: Session, product_id: int) -> dict[str, float | int | str]:
        return {
            "product_id": product_id,
            "total_rollup_tco2eq": RollupService.calculate_rollup(db, product_id),
            **RollupService.ACCEPTED_EMISSION_ROLLUP_AUTHORITY,
        }

    @staticmethod
    def calculate_rollup(db: Session, product_id: int) -> float:
        own_emissions = RollupService._latest_accepted_emission_value(db, product_id)
        child_structures = (
            db.query(ProductStructure)
            .filter(ProductStructure.parent_product_id == product_id)
            .all()
        )

        total_rollup_emissions = own_emissions
        for struct in child_structures:
            child_emissions = RollupService.calculate_rollup(db, struct.child_product_id)
            total_rollup_emissions += child_emissions * struct.quantity

        return round(total_rollup_emissions, 4)

    @staticmethod
    def _latest_accepted_emission_value(db: Session, product_id: int) -> float:
        accepted_emission = (
            db.query(AcceptedEmission)
            .filter(
                AcceptedEmission.product_id == product_id,
                AcceptedEmission.lifecycle_status == "CREATED",
            )
            .order_by(
                AcceptedEmission.accepted_at.desc(),
                AcceptedEmission.accepted_emission_id.desc(),
            )
            .first()
        )
        return accepted_emission.value_tco2eq if accepted_emission else 0.0
