# AuditLog Mirror Writer Retirement

## Goal

Stop creating the legacy `AuditLog` compatibility mirror while keeping
`AuditTrail` as the canonical acceptance commit record.

## Scope

- Remove the `AuditLog` write path from `GovernanceService.approve_submission`.
- Keep `AuditTrail` creation and integrity verification unchanged.
- Keep the `AuditLog` model/table for a later deletion PR.
- Update the deletion registry to mark the writer retired without retiring the
  model/table.

## Non-Goals

- Do not delete `database.models.AuditLog`.
- Do not add an Alembic drop migration.
- Do not remove `Submission.audit_log`.
- Do not change `AuditTrail` payload shape.
- Do not expand `DecisionReceipt`.

## Verification

- Approval writes `AuditTrail` and does not write `AuditLog`.
- Integrity verification remains AuditTrail-only and ignores manually seeded
  legacy `AuditLog` rows.
- The deletion registry records the writer retirement while keeping the candidate
  active.
