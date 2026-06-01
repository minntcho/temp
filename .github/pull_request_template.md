## Summary

-

## Validation

-

## Architecture impact

Use `N/A` only when the PR does not touch runtime state, replay/artifact state, legacy bridge state, governance decisions, or rollup authority.

- Policy fact changed:
- Fact kind: claim / observation / decision trace / applied value / bridge / artifact / scenario / none
- Plane touched: Runtime Authority / Replay Artifact / Legacy Bridge / none
- New live authority created? yes/no
- If yes, command service used:
- Initial observation mutated? yes/no
- Artifact/demo state made runtime-authoritative? yes/no
- Bridge state treated as canonical? yes/no
- Tests added or updated:
- Negative test needed? yes/no
- Deferred decision affected:

See `docs/architecture/runtime-authority-transition-plan.md` for the migration guardrails behind this checklist.
