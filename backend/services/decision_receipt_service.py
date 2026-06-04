from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from database.models import (
    AcceptedEmission,
    DecisionReceipt,
    RollupSnapshot,
    RollupSnapshotItem,
    RollupSnapshotStatusEvent,
)
from services.integrity_commit_service import canonical_hash
from services.runtime_id_generation import generate_unique_runtime_id
from services.rollup_receipt_policy_hash_service import RollupReceiptPolicyHashService


ROLLUP_PUBLISH_ACTION = "rollup_snapshot.publish"
ROLLUP_APPROVE_ACTION = "rollup_snapshot.approve"
ROLLUP_RETRACT_ACTION = "rollup_snapshot.retract"
ROLLUP_SUPERSEDE_ACTION = "rollup_snapshot.supersede"
ROLLUP_PUBLISH_INPUT_SCHEMA_VERSION = "rollup_publish_input_payload.v1"
ROLLUP_PUBLISH_RESULT_SCHEMA_VERSION = "rollup_publish_result_payload.v1"
ROLLUP_APPROVE_INPUT_SCHEMA_VERSION = "rollup_approve_input_payload.v1"
ROLLUP_APPROVE_RESULT_SCHEMA_VERSION = "rollup_approve_result_payload.v1"
ROLLUP_RETRACT_INPUT_SCHEMA_VERSION = "rollup_retract_input_payload.v1"
ROLLUP_RETRACT_RESULT_SCHEMA_VERSION = "rollup_retract_result_payload.v1"
ROLLUP_SUPERSEDE_INPUT_SCHEMA_VERSION = "rollup_supersede_input_payload.v1"
ROLLUP_SUPERSEDE_RESULT_SCHEMA_VERSION = "rollup_supersede_result_payload.v1"
IMPLEMENTATION_BOUND_REPRODUCIBILITY = "implementation_bound"


class DecisionReceiptService:
    @staticmethod
    def get_rollup_publish_receipt(
        db: Session,
        *,
        snapshot_id: str,
    ) -> dict[str, int | str | None]:
        snapshot = db.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot_id).first()
        if snapshot is None:
            raise KeyError(f"rollup snapshot not found: {snapshot_id}")

        receipt = (
            db.query(DecisionReceipt)
            .filter(
                DecisionReceipt.action == ROLLUP_PUBLISH_ACTION,
                DecisionReceipt.subject_type == "RollupSnapshot",
                DecisionReceipt.subject_id == snapshot_id,
            )
            .first()
        )
        if receipt is None:
            raise KeyError(f"decision receipt not found for rollup snapshot: {snapshot_id}")
        return DecisionReceiptService.decision_receipt_to_dict(receipt)

    @staticmethod
    def list_rollup_snapshot_receipts(
        db: Session,
        *,
        snapshot_id: str,
    ) -> list[dict[str, int | str | None]]:
        snapshot = db.query(RollupSnapshot).filter(RollupSnapshot.snapshot_id == snapshot_id).first()
        if snapshot is None:
            raise KeyError(f"rollup snapshot not found: {snapshot_id}")

        receipts = (
            db.query(DecisionReceipt)
            .filter(
                DecisionReceipt.subject_type == "RollupSnapshot",
                DecisionReceipt.subject_id == snapshot_id,
            )
            .order_by(
                DecisionReceipt.created_at,
                DecisionReceipt.decision_receipt_id,
            )
            .all()
        )
        return [DecisionReceiptService.decision_receipt_to_dict(receipt) for receipt in receipts]

    @staticmethod
    def create_rollup_publish_receipt(
        db: Session,
        *,
        snapshot: RollupSnapshot,
        status_event: RollupSnapshotStatusEvent,
        actor_user_id: str,
        actor_company_id: int | None,
        decided_at: str,
        input_payload: dict[str, Any],
        policy_bundle_hash: str | None = None,
        action_gate_hash: str | None = None,
    ) -> DecisionReceipt:
        result_payload = DecisionReceiptService.build_rollup_publish_result_payload(
            snapshot,
            status_event=status_event,
        )
        return DecisionReceiptService._create_receipt(
            db,
            snapshot=snapshot,
            status_event=status_event,
            action=ROLLUP_PUBLISH_ACTION,
            actor_user_id=actor_user_id,
            actor_company_id=actor_company_id,
            decided_at=decided_at,
            input_payload_schema_version=ROLLUP_PUBLISH_INPUT_SCHEMA_VERSION,
            input_payload=input_payload,
            result_payload_schema_version=ROLLUP_PUBLISH_RESULT_SCHEMA_VERSION,
            result_payload=result_payload,
            policy_bundle_hash=policy_bundle_hash,
            action_gate_hash=action_gate_hash,
        )

    @staticmethod
    def create_rollup_approve_receipt(
        db: Session,
        *,
        snapshot: RollupSnapshot,
        status_event: RollupSnapshotStatusEvent,
        actor_user_id: str,
        actor_company_id: int | None,
        decided_at: str,
        input_payload: dict[str, Any],
        policy_bundle_hash: str | None = None,
        action_gate_hash: str | None = None,
    ) -> DecisionReceipt:
        result_payload = DecisionReceiptService.build_rollup_approve_result_payload(
            snapshot,
            status_event=status_event,
        )
        return DecisionReceiptService._create_receipt(
            db,
            snapshot=snapshot,
            status_event=status_event,
            action=ROLLUP_APPROVE_ACTION,
            actor_user_id=actor_user_id,
            actor_company_id=actor_company_id,
            decided_at=decided_at,
            input_payload_schema_version=ROLLUP_APPROVE_INPUT_SCHEMA_VERSION,
            input_payload=input_payload,
            result_payload_schema_version=ROLLUP_APPROVE_RESULT_SCHEMA_VERSION,
            result_payload=result_payload,
            policy_bundle_hash=policy_bundle_hash,
            action_gate_hash=action_gate_hash,
        )

    @staticmethod
    def create_rollup_retract_receipt(
        db: Session,
        *,
        snapshot: RollupSnapshot,
        status_event: RollupSnapshotStatusEvent,
        actor_user_id: str,
        actor_company_id: int | None,
        decided_at: str,
        input_payload: dict[str, Any],
        policy_bundle_hash: str | None = None,
        action_gate_hash: str | None = None,
    ) -> DecisionReceipt:
        result_payload = DecisionReceiptService.build_rollup_retract_result_payload(
            snapshot,
            status_event=status_event,
        )
        return DecisionReceiptService._create_receipt(
            db,
            snapshot=snapshot,
            status_event=status_event,
            action=ROLLUP_RETRACT_ACTION,
            actor_user_id=actor_user_id,
            actor_company_id=actor_company_id,
            decided_at=decided_at,
            input_payload_schema_version=ROLLUP_RETRACT_INPUT_SCHEMA_VERSION,
            input_payload=input_payload,
            result_payload_schema_version=ROLLUP_RETRACT_RESULT_SCHEMA_VERSION,
            result_payload=result_payload,
            policy_bundle_hash=policy_bundle_hash,
            action_gate_hash=action_gate_hash,
        )

    @staticmethod
    def create_rollup_supersede_receipt(
        db: Session,
        *,
        snapshot: RollupSnapshot,
        status_event: RollupSnapshotStatusEvent,
        actor_user_id: str,
        actor_company_id: int | None,
        decided_at: str,
        input_payload: dict[str, Any],
        policy_bundle_hash: str | None = None,
        action_gate_hash: str | None = None,
    ) -> DecisionReceipt:
        result_payload = DecisionReceiptService.build_rollup_supersede_result_payload(
            snapshot,
            status_event=status_event,
        )
        return DecisionReceiptService._create_receipt(
            db,
            snapshot=snapshot,
            status_event=status_event,
            action=ROLLUP_SUPERSEDE_ACTION,
            actor_user_id=actor_user_id,
            actor_company_id=actor_company_id,
            decided_at=decided_at,
            input_payload_schema_version=ROLLUP_SUPERSEDE_INPUT_SCHEMA_VERSION,
            input_payload=input_payload,
            result_payload_schema_version=ROLLUP_SUPERSEDE_RESULT_SCHEMA_VERSION,
            result_payload=result_payload,
            policy_bundle_hash=policy_bundle_hash,
            action_gate_hash=action_gate_hash,
        )

    @staticmethod
    def _create_receipt(
        db: Session,
        *,
        snapshot: RollupSnapshot,
        status_event: RollupSnapshotStatusEvent,
        action: str,
        actor_user_id: str,
        actor_company_id: int | None,
        decided_at: str,
        input_payload_schema_version: str,
        input_payload: dict[str, Any],
        result_payload_schema_version: str,
        result_payload: dict[str, Any],
        policy_bundle_hash: str | None,
        action_gate_hash: str | None,
    ) -> DecisionReceipt:
        policy_bundle_hash = policy_bundle_hash or RollupReceiptPolicyHashService.policy_bundle_hash()
        action_gate_hash = action_gate_hash or RollupReceiptPolicyHashService.action_gate_hash(action)
        receipt = DecisionReceipt(
            decision_receipt_id=generate_unique_runtime_id(
                db,
                DecisionReceipt,
                "decision_receipt_id",
                "DR",
            ),
            status_event_id=status_event.event_id,
            action=action,
            subject_type="RollupSnapshot",
            subject_id=snapshot.snapshot_id,
            actor_user_id=actor_user_id,
            actor_company_id=actor_company_id,
            outcome="ALLOW",
            input_payload_schema_version=input_payload_schema_version,
            input_payload_hash=canonical_hash(input_payload),
            result_payload_schema_version=result_payload_schema_version,
            result_payload_hash=canonical_hash(result_payload),
            policy_bundle_hash=policy_bundle_hash,
            action_gate_hash=action_gate_hash,
            reproducibility_level=IMPLEMENTATION_BOUND_REPRODUCIBILITY,
            created_at=decided_at,
        )
        db.add(receipt)
        return receipt

    @staticmethod
    def decision_receipt_to_dict(receipt: DecisionReceipt) -> dict[str, int | str | None]:
        return {
            "decision_receipt_id": receipt.decision_receipt_id,
            "status_event_id": receipt.status_event_id,
            "action": receipt.action,
            "subject_type": receipt.subject_type,
            "subject_id": receipt.subject_id,
            "actor_user_id": receipt.actor_user_id,
            "actor_company_id": receipt.actor_company_id,
            "outcome": receipt.outcome,
            "input_payload_schema_version": receipt.input_payload_schema_version,
            "input_payload_hash": receipt.input_payload_hash,
            "result_payload_schema_version": receipt.result_payload_schema_version,
            "result_payload_hash": receipt.result_payload_hash,
            "policy_bundle_hash": receipt.policy_bundle_hash,
            "action_gate_hash": receipt.action_gate_hash,
            "reproducibility_level": receipt.reproducibility_level,
            "created_at": receipt.created_at,
        }

    @staticmethod
    def build_rollup_publish_input_payload(
        db: Session,
        snapshot: RollupSnapshot,
    ) -> dict[str, Any]:
        rows = (
            db.query(RollupSnapshotItem, AcceptedEmission.lifecycle_status)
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
        return {
            "schema_version": ROLLUP_PUBLISH_INPUT_SCHEMA_VERSION,
            "snapshot": {
                "snapshot_id": snapshot.snapshot_id,
                "status": snapshot.status,
            },
            "items": [
                {
                    "snapshot_item_id": item.snapshot_item_id,
                    "accepted_emission_id": item.accepted_emission_id,
                    "accepted_emission_lifecycle_status": lifecycle_status or "MISSING",
                    "scaled_value_tco2eq": item.scaled_value_tco2eq,
                    "bom_quantity": item.bom_quantity,
                }
                for item, lifecycle_status in rows
            ],
        }

    @staticmethod
    def build_rollup_approve_input_payload(
        db: Session,
        snapshot: RollupSnapshot,
    ) -> dict[str, Any]:
        items = (
            db.query(RollupSnapshotItem)
            .filter(RollupSnapshotItem.snapshot_id == snapshot.snapshot_id)
            .order_by(
                RollupSnapshotItem.product_id,
                RollupSnapshotItem.bom_edge_id,
                RollupSnapshotItem.accepted_emission_id,
            )
            .all()
        )
        return {
            "schema_version": ROLLUP_APPROVE_INPUT_SCHEMA_VERSION,
            "snapshot": {
                "snapshot_id": snapshot.snapshot_id,
                "status": snapshot.status,
            },
            "items": [
                {
                    "snapshot_item_id": item.snapshot_item_id,
                    "accepted_emission_id": item.accepted_emission_id,
                    "scaled_value_tco2eq": item.scaled_value_tco2eq,
                    "bom_quantity": item.bom_quantity,
                }
                for item in items
            ],
        }

    @staticmethod
    def build_rollup_retract_input_payload(
        db: Session,
        snapshot: RollupSnapshot,
        *,
        reason: str,
    ) -> dict[str, Any]:
        items = (
            db.query(RollupSnapshotItem)
            .filter(RollupSnapshotItem.snapshot_id == snapshot.snapshot_id)
            .order_by(
                RollupSnapshotItem.product_id,
                RollupSnapshotItem.bom_edge_id,
                RollupSnapshotItem.accepted_emission_id,
            )
            .all()
        )
        return {
            "schema_version": ROLLUP_RETRACT_INPUT_SCHEMA_VERSION,
            "snapshot": {
                "snapshot_id": snapshot.snapshot_id,
                "status": snapshot.status,
            },
            "reason": reason,
            "items": [
                {
                    "snapshot_item_id": item.snapshot_item_id,
                    "accepted_emission_id": item.accepted_emission_id,
                    "scaled_value_tco2eq": item.scaled_value_tco2eq,
                    "bom_quantity": item.bom_quantity,
                }
                for item in items
            ],
        }

    @staticmethod
    def build_rollup_supersede_input_payload(
        db: Session,
        snapshot: RollupSnapshot,
        *,
        replacement_snapshot_id: str,
        reason: str,
    ) -> dict[str, Any]:
        replacement = (
            db.query(RollupSnapshot)
            .filter(RollupSnapshot.snapshot_id == replacement_snapshot_id)
            .one()
        )
        items = (
            db.query(RollupSnapshotItem)
            .filter(RollupSnapshotItem.snapshot_id == snapshot.snapshot_id)
            .order_by(
                RollupSnapshotItem.product_id,
                RollupSnapshotItem.bom_edge_id,
                RollupSnapshotItem.accepted_emission_id,
            )
            .all()
        )
        return {
            "schema_version": ROLLUP_SUPERSEDE_INPUT_SCHEMA_VERSION,
            "snapshot": {
                "snapshot_id": snapshot.snapshot_id,
                "status": snapshot.status,
            },
            "replacement_snapshot": {
                "snapshot_id": replacement.snapshot_id,
                "status": replacement.status,
            },
            "reason": reason,
            "items": [
                {
                    "snapshot_item_id": item.snapshot_item_id,
                    "accepted_emission_id": item.accepted_emission_id,
                    "scaled_value_tco2eq": item.scaled_value_tco2eq,
                    "bom_quantity": item.bom_quantity,
                }
                for item in items
            ],
        }

    @staticmethod
    def build_rollup_publish_result_payload(
        snapshot: RollupSnapshot,
        *,
        status_event: RollupSnapshotStatusEvent,
    ) -> dict[str, Any]:
        return {
            "schema_version": ROLLUP_PUBLISH_RESULT_SCHEMA_VERSION,
            "snapshot": {
                "snapshot_id": snapshot.snapshot_id,
                "status": snapshot.status,
                "status_changed_by": snapshot.status_changed_by,
                "status_changed_at": snapshot.status_changed_at,
            },
            "status_event_id": status_event.event_id,
        }

    @staticmethod
    def build_rollup_approve_result_payload(
        snapshot: RollupSnapshot,
        *,
        status_event: RollupSnapshotStatusEvent,
    ) -> dict[str, Any]:
        return {
            "schema_version": ROLLUP_APPROVE_RESULT_SCHEMA_VERSION,
            "snapshot": {
                "snapshot_id": snapshot.snapshot_id,
                "status": snapshot.status,
                "status_changed_by": snapshot.status_changed_by,
                "status_changed_at": snapshot.status_changed_at,
            },
            "status_event_id": status_event.event_id,
        }

    @staticmethod
    def build_rollup_retract_result_payload(
        snapshot: RollupSnapshot,
        *,
        status_event: RollupSnapshotStatusEvent,
    ) -> dict[str, Any]:
        return {
            "schema_version": ROLLUP_RETRACT_RESULT_SCHEMA_VERSION,
            "snapshot": {
                "snapshot_id": snapshot.snapshot_id,
                "status": snapshot.status,
                "status_changed_by": snapshot.status_changed_by,
                "status_changed_at": snapshot.status_changed_at,
            },
            "status_event_id": status_event.event_id,
            "reason": status_event.reason,
        }

    @staticmethod
    def build_rollup_supersede_result_payload(
        snapshot: RollupSnapshot,
        *,
        status_event: RollupSnapshotStatusEvent,
    ) -> dict[str, Any]:
        return {
            "schema_version": ROLLUP_SUPERSEDE_RESULT_SCHEMA_VERSION,
            "snapshot": {
                "snapshot_id": snapshot.snapshot_id,
                "status": snapshot.status,
                "status_changed_by": snapshot.status_changed_by,
                "status_changed_at": snapshot.status_changed_at,
            },
            "status_event_id": status_event.event_id,
            "replacement_snapshot_id": status_event.replacement_snapshot_id,
            "reason": status_event.reason,
        }
