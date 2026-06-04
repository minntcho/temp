from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from database.models import (
    AcceptedEmission,
    Product,
    ProductStructure,
    RollupSnapshot,
    RollupSnapshotItem,
    RollupSnapshotStatusEvent,
)
from services.decision_receipt_service import DecisionReceiptService
from services.runtime_id_generation import generate_unique_runtime_id


class RollupSnapshotCreationError(ValueError):
    pass


class InvalidRollupSnapshotTransition(ValueError):
    pass


class RollupSnapshotCommandService:
    @staticmethod
    def create_for_product(
        db: Session,
        product_id: int,
        *,
        reporting_period: str,
        created_by: str,
        created_at: str,
    ) -> dict[str, int | float | str]:
        try:
            product = db.query(Product).filter(Product.product_id == product_id).first()
            if product is None:
                raise KeyError(f"product not found: {product_id}")

            snapshot_id = generate_unique_runtime_id(db, RollupSnapshot, "snapshot_id", "RS")
            included_items = RollupSnapshotCommandService._collect_items(
                db,
                product_id,
                reporting_period=reporting_period,
                bom_quantity=1.0,
                bom_edge_id=None,
                visited_product_ids=set(),
            )
            total_tco2eq = round(sum(item["scaled_value_tco2eq"] for item in included_items), 4)
            snapshot = RollupSnapshot(
                snapshot_id=snapshot_id,
                product_id=product.product_id,
                owner_org_id=product.company_id,
                reporting_period=reporting_period,
                total_tco2eq=total_tco2eq,
                direct_combustion_tco2eq=0.0,
                purchased_energy_tco2eq=0.0,
                upstream_embodied_tco2eq=total_tco2eq,
                proxy_estimated_tco2eq=0.0,
                status="DRAFT",
                created_by=created_by,
                created_at=created_at,
                status_changed_by=created_by,
                status_changed_at=created_at,
            )
            db.add(snapshot)
            db.flush()

            for item in included_items:
                db.add(
                    RollupSnapshotItem(
                        snapshot_item_id=generate_unique_runtime_id(
                            db,
                            RollupSnapshotItem,
                            "snapshot_item_id",
                            "RSI",
                        ),
                        snapshot_id=snapshot.snapshot_id,
                        accepted_emission_id=str(item["accepted_emission_id"]),
                        product_id=int(item["product_id"]),
                        source_org_id=item["source_org_id"],
                        bom_edge_id=item["bom_edge_id"],
                        bom_quantity=float(item["bom_quantity"]),
                        bom_unit="unit",
                        scaled_value_tco2eq=float(item["scaled_value_tco2eq"]),
                        bucket="accepted_emission",
                        included_by=created_by,
                        included_at=created_at,
                    )
                )
            db.commit()
            db.refresh(snapshot)
            return rollup_snapshot_to_dict(snapshot, item_count=len(included_items))
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def mark_ready_for_review(
        db: Session,
        snapshot_id: str,
        *,
        changed_by: str,
        changed_at: str,
    ) -> dict[str, int | float | str | None]:
        return RollupSnapshotCommandService._mark_status(
            db,
            snapshot_id,
            from_status="DRAFT",
            to_status="READY_FOR_REVIEW",
            changed_by=changed_by,
            changed_at=changed_at,
        )

    @staticmethod
    def mark_approved(
        db: Session,
        snapshot_id: str,
        *,
        changed_by: str,
        changed_by_company_id: int | None = None,
        changed_at: str,
    ) -> dict[str, int | float | str | None]:
        return RollupSnapshotCommandService._mark_status(
            db,
            snapshot_id,
            from_status="READY_FOR_REVIEW",
            to_status="APPROVED",
            changed_by=changed_by,
            changed_by_company_id=changed_by_company_id,
            changed_at=changed_at,
            decision_receipt_kind="approve",
        )

    @staticmethod
    def revoke_approval(
        db: Session,
        snapshot_id: str,
        *,
        changed_by: str,
        changed_at: str,
        reason: str,
    ) -> dict[str, int | float | str | None]:
        normalized_reason = reason.strip()
        if not normalized_reason:
            raise ValueError("reason is required for approval revocation")

        return RollupSnapshotCommandService._mark_status(
            db,
            snapshot_id,
            from_status="APPROVED",
            to_status="READY_FOR_REVIEW",
            changed_by=changed_by,
            changed_at=changed_at,
            reason=normalized_reason,
        )

    @staticmethod
    def retract_published(
        db: Session,
        snapshot_id: str,
        *,
        changed_by: str,
        changed_by_company_id: int | None = None,
        changed_at: str,
        reason: str,
    ) -> dict[str, int | float | str | None]:
        normalized_reason = reason.strip()
        if not normalized_reason:
            raise ValueError("reason is required for published snapshot retraction")

        return RollupSnapshotCommandService._mark_status(
            db,
            snapshot_id,
            from_status="PUBLISHED",
            to_status="RETRACTED",
            changed_by=changed_by,
            changed_by_company_id=changed_by_company_id,
            changed_at=changed_at,
            reason=normalized_reason,
            decision_receipt_kind="retract",
        )

    @staticmethod
    def supersede_published(
        db: Session,
        snapshot_id: str,
        *,
        replacement_snapshot_id: str,
        changed_by: str,
        changed_by_company_id: int | None = None,
        changed_at: str,
        reason: str,
    ) -> dict[str, int | float | str | None]:
        normalized_replacement_snapshot_id = replacement_snapshot_id.strip()
        if not normalized_replacement_snapshot_id:
            raise ValueError("replacement_snapshot_id is required for published snapshot supersede")
        normalized_reason = reason.strip()
        if not normalized_reason:
            raise ValueError("reason is required for published snapshot supersede")

        return RollupSnapshotCommandService._mark_status(
            db,
            snapshot_id,
            from_status="PUBLISHED",
            to_status="SUPERSEDED",
            changed_by=changed_by,
            changed_by_company_id=changed_by_company_id,
            changed_at=changed_at,
            reason=normalized_reason,
            replacement_snapshot_id=normalized_replacement_snapshot_id,
            before_transition=lambda session, snapshot: RollupSnapshotCommandService._assert_replacement_snapshot_published(
                session,
                snapshot,
                replacement_snapshot_id=normalized_replacement_snapshot_id,
            ),
            decision_receipt_kind="supersede",
        )

    @staticmethod
    def mark_published(
        db: Session,
        snapshot_id: str,
        *,
        changed_by: str,
        changed_by_company_id: int | None = None,
        changed_at: str,
    ) -> dict[str, int | float | str | None]:
        return RollupSnapshotCommandService._mark_status(
            db,
            snapshot_id,
            from_status="APPROVED",
            to_status="PUBLISHED",
            changed_by=changed_by,
            changed_by_company_id=changed_by_company_id,
            changed_at=changed_at,
            before_transition=RollupSnapshotCommandService._assert_snapshot_items_publishable,
            decision_receipt_kind="publish",
        )

    @staticmethod
    def _mark_status(
        db: Session,
        snapshot_id: str,
        *,
        from_status: str,
        to_status: str,
        changed_by: str,
        changed_by_company_id: int | None = None,
        changed_at: str,
        reason: str | None = None,
        replacement_snapshot_id: str | None = None,
        before_transition: Callable[[Session, RollupSnapshot], None] | None = None,
        decision_receipt_kind: str | None = None,
    ) -> dict[str, int | float | str | None]:
        try:
            snapshot = db.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot_id).first()
            if snapshot is None:
                raise KeyError(f"rollup snapshot not found: {snapshot_id}")
            if snapshot.status != from_status:
                raise InvalidRollupSnapshotTransition(
                    f"rollup snapshot {snapshot_id} cannot transition from {snapshot.status} to {to_status}"
                )

            item_count = (
                db.query(RollupSnapshotItem)
                .filter(RollupSnapshotItem.snapshot_id == snapshot.snapshot_id)
                .count()
            )
            if before_transition is not None:
                before_transition(db, snapshot)
            decision_input_payload = None
            if decision_receipt_kind == "approve":
                decision_input_payload = DecisionReceiptService.build_rollup_approve_input_payload(db, snapshot)
            elif decision_receipt_kind == "publish":
                decision_input_payload = DecisionReceiptService.build_rollup_publish_input_payload(db, snapshot)
            elif decision_receipt_kind == "retract":
                decision_input_payload = DecisionReceiptService.build_rollup_retract_input_payload(
                    db,
                    snapshot,
                    reason=reason or "",
                )
            elif decision_receipt_kind == "supersede":
                decision_input_payload = DecisionReceiptService.build_rollup_supersede_input_payload(
                    db,
                    snapshot,
                    replacement_snapshot_id=replacement_snapshot_id or "",
                    reason=reason or "",
                )

            status_event = RollupSnapshotStatusEvent(
                event_id=generate_unique_runtime_id(
                    db,
                    RollupSnapshotStatusEvent,
                    "event_id",
                    "RSSE",
                ),
                snapshot_id=snapshot.snapshot_id,
                from_status=from_status,
                to_status=to_status,
                actor=changed_by,
                reason=reason,
                replacement_snapshot_id=replacement_snapshot_id,
                created_at=changed_at,
            )
            db.add(status_event)
            snapshot.status = to_status
            snapshot.status_changed_by = changed_by
            snapshot.status_changed_at = changed_at
            if decision_receipt_kind == "approve":
                DecisionReceiptService.create_rollup_approve_receipt(
                    db,
                    snapshot=snapshot,
                    status_event=status_event,
                    actor_user_id=changed_by,
                    actor_company_id=changed_by_company_id,
                    decided_at=changed_at,
                    input_payload=decision_input_payload or {},
                )
            elif decision_receipt_kind == "retract":
                DecisionReceiptService.create_rollup_retract_receipt(
                    db,
                    snapshot=snapshot,
                    status_event=status_event,
                    actor_user_id=changed_by,
                    actor_company_id=changed_by_company_id,
                    decided_at=changed_at,
                    input_payload=decision_input_payload or {},
                )
            elif decision_receipt_kind == "supersede":
                DecisionReceiptService.create_rollup_supersede_receipt(
                    db,
                    snapshot=snapshot,
                    status_event=status_event,
                    actor_user_id=changed_by,
                    actor_company_id=changed_by_company_id,
                    decided_at=changed_at,
                    input_payload=decision_input_payload or {},
                )
            elif decision_receipt_kind == "publish":
                DecisionReceiptService.create_rollup_publish_receipt(
                    db,
                    snapshot=snapshot,
                    status_event=status_event,
                    actor_user_id=changed_by,
                    actor_company_id=changed_by_company_id,
                    decided_at=changed_at,
                    input_payload=decision_input_payload or {},
                )
            db.commit()
            db.refresh(snapshot)
            return rollup_snapshot_to_dict(snapshot, item_count=item_count)
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def _assert_replacement_snapshot_published(
        db: Session,
        snapshot: RollupSnapshot,
        *,
        replacement_snapshot_id: str,
    ) -> None:
        if snapshot.snapshot_id == replacement_snapshot_id:
            raise InvalidRollupSnapshotTransition("replacement rollup snapshot must be different from source snapshot")

        replacement = (
            db.query(RollupSnapshot)
            .filter(RollupSnapshot.snapshot_id == replacement_snapshot_id)
            .first()
        )
        if replacement is None:
            raise KeyError(f"replacement rollup snapshot not found: {replacement_snapshot_id}")
        if replacement.status != "PUBLISHED":
            raise InvalidRollupSnapshotTransition(
                f"replacement rollup snapshot {replacement_snapshot_id} must be PUBLISHED"
            )

    @staticmethod
    def _assert_snapshot_items_publishable(db: Session, snapshot: RollupSnapshot) -> None:
        rows = (
            db.query(RollupSnapshotItem.accepted_emission_id, AcceptedEmission.lifecycle_status)
            .outerjoin(
                AcceptedEmission,
                RollupSnapshotItem.accepted_emission_id == AcceptedEmission.accepted_emission_id,
            )
            .filter(RollupSnapshotItem.snapshot_id == snapshot.snapshot_id)
            .order_by(
                RollupSnapshotItem.product_id,
                RollupSnapshotItem.bom_edge_id,
                RollupSnapshotItem.accepted_emission_id,
            )
            .all()
        )
        blocked_items = [
            f"{accepted_emission_id}:{lifecycle_status or 'MISSING'}"
            for accepted_emission_id, lifecycle_status in rows
            if lifecycle_status != "CREATED"
        ]
        if blocked_items:
            raise InvalidRollupSnapshotTransition(
                "accepted emissions are no longer publishable: " + ", ".join(blocked_items)
            )

    @staticmethod
    def _collect_items(
        db: Session,
        product_id: int,
        *,
        reporting_period: str,
        bom_quantity: float,
        bom_edge_id: str | None,
        visited_product_ids: set[int],
    ) -> list[dict[str, int | float | str | None]]:
        if product_id in visited_product_ids:
            raise RollupSnapshotCreationError(f"cycle detected in product structure at product {product_id}")

        next_visited_product_ids = {*visited_product_ids, product_id}
        items: list[dict[str, int | float | str | None]] = []
        accepted_emission = RollupSnapshotCommandService._latest_accepted_emission(
            db,
            product_id,
            reporting_period=reporting_period,
        )
        if accepted_emission is not None:
            items.append(
                {
                    "accepted_emission_id": accepted_emission.accepted_emission_id,
                    "product_id": accepted_emission.product_id,
                    "source_org_id": accepted_emission.company_id,
                    "bom_edge_id": bom_edge_id,
                    "bom_quantity": bom_quantity,
                    "scaled_value_tco2eq": round(accepted_emission.value_tco2eq * bom_quantity, 4),
                }
            )

        child_structures = (
            db.query(ProductStructure)
            .filter(ProductStructure.parent_product_id == product_id)
            .order_by(ProductStructure.struct_id)
            .all()
        )
        for struct in child_structures:
            items.extend(
                RollupSnapshotCommandService._collect_items(
                    db,
                    struct.child_product_id,
                    reporting_period=reporting_period,
                    bom_quantity=bom_quantity * struct.quantity,
                    bom_edge_id=str(struct.struct_id),
                    visited_product_ids=next_visited_product_ids,
                )
            )
        return items

    @staticmethod
    def _latest_accepted_emission(
        db: Session,
        product_id: int,
        *,
        reporting_period: str,
    ) -> AcceptedEmission | None:
        return (
            db.query(AcceptedEmission)
            .filter(
                AcceptedEmission.product_id == product_id,
                AcceptedEmission.reporting_month == reporting_period,
                AcceptedEmission.lifecycle_status == "CREATED",
            )
            .order_by(
                AcceptedEmission.accepted_at.desc(),
                AcceptedEmission.version.desc(),
                AcceptedEmission.accepted_emission_id.desc(),
            )
            .first()
        )

def rollup_snapshot_to_dict(snapshot: RollupSnapshot, *, item_count: int) -> dict[str, int | float | str | None]:
    return {
        "snapshot_id": snapshot.snapshot_id,
        "product_id": snapshot.product_id,
        "owner_org_id": snapshot.owner_org_id,
        "reporting_period": snapshot.reporting_period,
        "total_tco2eq": snapshot.total_tco2eq,
        "status": snapshot.status,
        "created_by": snapshot.created_by,
        "created_at": snapshot.created_at,
        "status_changed_by": snapshot.status_changed_by,
        "status_changed_at": snapshot.status_changed_at,
        "item_count": item_count,
    }
