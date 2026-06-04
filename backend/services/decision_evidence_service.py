from __future__ import annotations

from sqlalchemy.orm import Session

from database.models import DecisionAttempt, DecisionReceipt, RollupSnapshot
from services.decision_attempt_service import DecisionAttemptService
from services.decision_receipt_service import DecisionReceiptService


class DecisionEvidenceService:
    @staticmethod
    def list_rollup_snapshot_evidence(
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
            .all()
        )
        attempts = (
            db.query(DecisionAttempt)
            .filter(
                DecisionAttempt.subject_type == "RollupSnapshot",
                DecisionAttempt.subject_id == snapshot_id,
            )
            .all()
        )

        evidence = [
            {"evidence_type": "receipt", **DecisionReceiptService.decision_receipt_to_dict(receipt)}
            for receipt in receipts
        ]
        evidence.extend(
            {"evidence_type": "attempt", **DecisionAttemptService.decision_attempt_to_dict(attempt)}
            for attempt in attempts
        )
        return sorted(evidence, key=DecisionEvidenceService._sort_key)

    @staticmethod
    def _sort_key(item: dict[str, int | str | None]) -> tuple[str, str, str]:
        evidence_id = item.get("decision_receipt_id") or item.get("decision_attempt_id") or ""
        return (
            str(item.get("created_at") or ""),
            str(item.get("evidence_type") or ""),
            str(evidence_id),
        )
