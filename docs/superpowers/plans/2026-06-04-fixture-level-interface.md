# Fixture Level Interface Plan

Status: design note. This records the target direction for keeping existing
Level 2 generated artifact bundles useful while introducing Level 3 command
replay and, later, small Level 4 end-to-end fixture checks.

## Purpose

The synthetic generator should keep producing deterministic scenarios and
portable artifact bundles. It must not become the authority for live review,
governance, rollup, receipt, or trace decisions.

The next fixture direction is to put multiple fixture levels behind one
fixture-pack lifecycle while keeping their contracts distinct:

```text
common lifecycle: discover -> validate -> import/replay -> assert -> export/compare

Level 2 contract: generated row artifacts
Level 3 contract: backend command inputs
Level 4 contract: API/E2E scenarios
```

The goal is coexistence during migration, not a one-shot rewrite.

## Current Level 2

Current generator output is a Level 2 contract:

```text
manifest.json
artifacts/db_seed/*.jsonl
artifacts/analysis/review_events.jsonl
artifacts/analysis/applied_results.jsonl
artifacts/review_context/submission_analysis_queue_links.jsonl
exports/** compatibility CSV
```

This is valuable because it is deterministic, fast, portable, hashable, and
easy to import into tests. Its risk is that generated authority-shaped rows can
drift from the backend command path when runtime authority evolves.

The recent `applied_results.review_event_id` fix is an example: the backend
trace path expected explicit review-event linkage, but the generator had to be
updated separately because it was materializing `applied_results` rows itself.

## Target Coexistence Model

A fixture pack may contain more than one level:

```text
fixture-pack/
  manifest.json

  artifacts/
    analysis/
      review_events.jsonl
      applied_results.jsonl

  when/
    review_outcome_commands.jsonl

  then/
    assertions.jsonl

  realized/
    review_events.jsonl
    applied_results.jsonl
```

`artifacts/` is the existing Level 2 row contract.

`when/` is the Level 3 command contract. It describes intent, actor, target,
decision, inputs, and preconditions. It must not carry backend-owned result
ids, audit hashes, event sequence numbers, or final status rows.

`then/` is the assertion contract. It should express invariants rather than
exact golden-row equality.

`realized/` is a cache/export produced by a backend replay harness after it
executes commands. It is useful for diffing, debugging, and fast checks, but it
is not the source of truth.

## Ownership Boundary

Generator responsibilities:

- create deterministic Given state;
- create command inputs under `when/`;
- create invariant assertions under `then/`;
- keep Level 2 row artifacts during the transition;
- avoid importing backend runtime modules or writing directly to the DB.

Backend fixture harness responsibilities:

- import Given state through explicit importers;
- resolve command targets and actors;
- check command preconditions;
- call backend command services such as `AnalysisReviewCommandService`;
- collect receipts or command results;
- export `realized/` rows when requested;
- evaluate `then/` invariants.

Backend command services remain responsible for authority-shaped results:

- `AnalysisReviewEvent`;
- `AnalysisAppliedResult`;
- `AcceptedEmission`;
- `RollupSnapshot` state events;
- `DecisionReceipt`;
- integrity or committed trace payloads.

## Command Schema Direction

A Level 3 review outcome command should describe intent:

```json
{
  "schema_version": "review_outcome_command.v1",
  "command_id": "cmd.review.000001",
  "idempotency_key": "fixture.review.000001",
  "actor": {
    "user_key": "user.lges.reviewer"
  },
  "target": {
    "review_item_key": "review_item.missing_amount.000001"
  },
  "decision": {
    "action": "ACCEPT_PROXY",
    "reason_code": "proxy_reasonable",
    "comment": "accepted baseline proxy"
  },
  "inputs": {
    "applied_value": "12400",
    "applied_unit": "kWh"
  },
  "preconditions": {
    "review_item_status": "PENDING"
  }
}
```

The command should not include:

- `review_event_id`;
- `applied_id`;
- final queue status rows;
- receipt hash values;
- DB auto-increment ids;
- backend-generated timestamps except as explicit command occurrence time.

Use fixture keys instead of DB-owned ids once a resolver exists. The first
sidecar can reuse existing deterministic runtime ids where necessary, but that
should be treated as a migration convenience rather than the final command
contract.

## Assertion Direction

Assertions should verify domain invariants:

```json
{
  "command_id": "cmd.review.000001",
  "assert": "created.applied_result.has_review_event_link",
  "op": "equals",
  "value": true
}
```

Prefer invariants such as:

- one review event was created;
- applied result links to the created review event;
- action and resolution status match the transition catalog;
- rejected or evidence-request commands do not create applied results;
- accepted emissions or rollup receipts exist only after their command boundary.

Avoid broad exact-row golden comparisons for backend-owned fields. Exact rows
may be useful only as `realized/` cache or narrow shadow-diff evidence.

## Migration Steps

1. Keep Level 2 artifacts unchanged.

2. Add a Level 2.5 command sidecar:

```text
when/review_outcome_commands.jsonl
```

The generator still emits `review_events.jsonl` and `applied_results.jsonl`.

3. Add a command schema validator.

Validate `when/review_outcome_commands.jsonl` without executing backend services.

4. Add a small replay runner.

Read commands, resolve targets, call `AnalysisReviewCommandService`, and return
a receipt-like result.

5. Add `realized/` export.

Export backend-created `review_events` and `applied_results` for diffing and
debugging.

6. Add invariant assertions.

Use `then/assertions.jsonl` to prove command outcomes without locking every
backend-owned row field.

7. Shadow-compare Level 2 and realized outputs.

Compare only meaning-bearing fields: target review item, action, applied value,
status transition, and review-event linkage.

8. Deprecate direct Level 2 authority rows only after replay and assertion
coverage is stable.

## First PR Candidate

The smallest useful next PR is:

```text
generator emits review_outcome_commands.jsonl as an optional sidecar
manifest records it as a command artifact
tools tests validate command count, schema version, action, target, and inputs
existing review_events/applied_results output remains unchanged
```

This keeps current tests and importers stable while creating the first stable
surface for Level 3 replay work.

## Non-goals

- Do not replace the current generator in one PR.
- Do not make the generator import backend services.
- Do not write directly from the generator to the runtime database.
- Do not force Level 2, Level 3, and Level 4 into one row schema.
- Do not make HTTP/API E2E the first Level 3 replay path.
- Do not remove existing artifact imports until the replay path has stable
  tests and documented retirement conditions.
