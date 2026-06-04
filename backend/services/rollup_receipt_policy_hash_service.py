from __future__ import annotations

from security.authz import Action, describe_action_policy
from services.integrity_commit_service import canonical_hash


ROLLUP_RECEIPT_POLICY_BUNDLE_SCHEMA_VERSION = "rollup_receipt_policy_bundle.v0"
ROLLUP_RECEIPT_ACTION_GATE_SCHEMA_VERSION = "rollup_receipt_action_gate.v0"

_RECEIPT_ACTIONS = (
    Action.ROLLUP_SNAPSHOT_APPROVE,
    Action.ROLLUP_SNAPSHOT_PUBLISH,
    Action.ROLLUP_SNAPSHOT_RETRACT,
    Action.ROLLUP_SNAPSHOT_SUPERSEDE,
)

_ACTION_GATES: dict[Action, dict[str, object]] = {
    Action.ROLLUP_SNAPSHOT_APPROVE: {
        "from_status": "READY_FOR_REVIEW",
        "to_status": "APPROVED",
        "preconditions": [],
    },
    Action.ROLLUP_SNAPSHOT_PUBLISH: {
        "from_status": "APPROVED",
        "to_status": "PUBLISHED",
        "preconditions": [
            "snapshot_items_accepted_emissions_lifecycle_status_created",
        ],
    },
    Action.ROLLUP_SNAPSHOT_RETRACT: {
        "from_status": "PUBLISHED",
        "to_status": "RETRACTED",
        "preconditions": [
            "reason_required",
        ],
    },
    Action.ROLLUP_SNAPSHOT_SUPERSEDE: {
        "from_status": "PUBLISHED",
        "to_status": "SUPERSEDED",
        "preconditions": [
            "replacement_snapshot_id_required",
            "replacement_snapshot_status_published",
            "reason_required",
        ],
    },
}


class RollupReceiptPolicyHashService:
    @staticmethod
    def policy_bundle_hash() -> str:
        return canonical_hash(RollupReceiptPolicyHashService.policy_bundle_payload())

    @staticmethod
    def action_gate_hash(action: str) -> str:
        return canonical_hash(RollupReceiptPolicyHashService.action_gate_payload(action))

    @staticmethod
    def policy_bundle_payload() -> dict[str, object]:
        return {
            "schema_version": ROLLUP_RECEIPT_POLICY_BUNDLE_SCHEMA_VERSION,
            "reproducibility_level": "implementation_bound",
            "policy_source": "security.authz.v1+rollup_snapshot_command_service.v1",
            "authz": [
                describe_action_policy(action)
                for action in _RECEIPT_ACTIONS
            ],
            "action_gates": [
                RollupReceiptPolicyHashService.action_gate_payload(action.value)
                for action in _RECEIPT_ACTIONS
            ],
        }

    @staticmethod
    def action_gate_payload(action: str) -> dict[str, object]:
        action_member = Action(action)
        gate = _ACTION_GATES[action_member]
        return {
            "schema_version": ROLLUP_RECEIPT_ACTION_GATE_SCHEMA_VERSION,
            "action": action_member.value,
            "authz": describe_action_policy(action_member),
            "command_guard": gate,
        }
