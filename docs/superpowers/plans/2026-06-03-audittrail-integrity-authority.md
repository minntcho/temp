# AuditTrail Integrity Authority Plan

**Goal:** Pin accepted-submission integrity verification to `AuditTrail` before
any `AuditLog` retirement work.

**Architecture:** `AuditTrail` is the canonical acceptance commit record for
`GovernanceService.verify_integrity`. `AuditLog` remains a compatibility mirror
that is still written during approval. This PR does not delete `AuditLog`; it
only proves that integrity verification does not read or fall back to it.

## Scope

- Add tests that verification succeeds when `AuditLog` is missing.
- Add tests that verification ignores a mismatched `AuditLog.snapshot_hash`.
- Add tests that verification fails closed when `AuditTrail` is missing, even if
  an `AuditLog` row still exists.
- Update retirement docs to show Wave 2 has started but `AuditLog` is not
  retired.
- Update architecture docs so they no longer describe `AuditTrail` as unwritten.

## Non-Goals

- Do not delete `AuditLog`.
- Do not stop writing the compatibility `AuditLog` mirror.
- Do not expand `DecisionReceipt` beyond rollup publish.
- Do not introduce ActionGatePolicy or policy bundles.
- Do not change replay/artifact or `ValidationLog` bridge boundaries.

## Verification

- `backend/tests/test_governance_analysis_events.py`
- `backend/tests/test_runtime_authority_deletion_candidates_doc.py`
- full backend `pytest`
