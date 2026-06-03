# AuditLog Model Retirement

## Goal

Remove the legacy `AuditLog` model/table after `AuditTrail` is pinned as the
canonical integrity commit record and the compatibility writer is retired.

## Scope

- Remove `database.models.AuditLog` and `Submission.audit_log`.
- Add an Alembic revision that drops `audit_logs`.
- Keep `AuditTrail` creation and `verify_integrity` unchanged.
- Move `database.models.AuditLog` from active deletion candidates to retired
  candidates.

## Non-Goals

- Do not change `AuditTrail` payload shape.
- Do not remove `AuditTrail`.
- Do not expand `DecisionReceipt`.
- Do not change governance approval or rejection semantics beyond removing the
  legacy model/table.

## Verification

- Boundary tests prove `AuditLog` is absent from runtime metadata.
- Governance tests prove approval still writes `AuditTrail` and integrity verify
  still reads `AuditTrail`.
- Deletion registry tests prove the candidate is retired, not active.
