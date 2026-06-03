# DecisionReceipt Read Surface

## Goal

Expose the minimal recorded evidence for a successful rollup publish transition
without adding replay, verification, or policy catalog behavior.

## Scope

- Add `rollup_snapshot.decision_receipt.read` as a read action.
- Add `GET /api/rollup-snapshots/{snapshot_id}/decision-receipt`.
- Return stored receipt metadata and canonical hashes for
  `rollup_snapshot.publish`.
- Keep the response read-only and hash-only; do not expose reconstructed input or
  result payload bodies.

## Non-Goals

- Do not create DENY receipts.
- Do not add ActionGatePolicy or policy bundles.
- Do not add receipt replay or verification.
- Do not replace `RollupSnapshotStatusEvent`.
- Do not delete `AuditLog` or other compatibility records.

## Verification

- Route tests cover successful lookup, missing receipt 404, and non-Tier-0
  rejection.
- AuthZ tests pin the dotted action string and default Tier-0 gate.
