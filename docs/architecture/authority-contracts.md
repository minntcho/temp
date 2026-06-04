# Authority Contracts (v1 draft)

## Status

Draft. This document is intentionally written **before** the implementation PRs. It
pins the contract surfaces that AuthZ, integrity, and (later) policy plug into. Code
should not move until the vocabulary here is agreed, because the current "security
bugs" are really *contract absences*:

- `tier_level` conflates **supply-chain position** with **action permission**.
- The integrity hash never defines **what it commits to** (today it hashes a
  hardcoded constant, not the submission payload).

Fixing those as isolated patches closes holes without creating the central
vocabulary. Pinning the contracts first makes the patches fall into place.

This document defines three contracts plus an explicit scope boundary:

1. Principal / AuthZ Contract
2. Integrity Commit Contract
3. Policy Catalog Extension Point (named here, designed in phase 2)

---

## 1. Principal / AuthZ Contract

### 1.1 Core rule

> A route knows an **Action**, never a tier number.
> The server is always the source of truth. The frontend mirrors a principal for
> navigation and UX hints only.

`allowed_tiers=[0]` is currently inlined in **25 call sites across 7 route files**.
That integer is doing policy work in the wrong place. It is replaced by a single
action-based seam.

### 1.2 Two-layer principal

Authority is split into a **minimal token** (transport) and a **resolved runtime
principal** (authoritative, fetched on demand). Permissions are never trusted from
the token.

**Token principal — JWT claims (minimal):**

```text
sub               : str   # subject (email)
company_id        : int
principal_version : int   # bump to invalidate issued tokens
iat / exp         : int
```

> Implementation note: PR5 removes `tier_level` from the token after
> `/api/auth/me` ships and the frontend reads the runtime principal from there.

**Runtime principal — `GET /api/auth/me` (authoritative, resolved server-side):**

```text
user              : { user_id, email }
company           : { company_id, name }
supply_chain_tier : int        # 0/1/2 — ORG POSITION, not a permission
roles             : [str]      # e.g. buyer_admin, supplier_admin, operator
                               # (the Role table exists today but is unused)
capabilities      : [Action]   # resolved server-side; FRONTEND HINT ONLY
```

Contract statements:

- `supply_chain_tier` and `capabilities` are **different axes**. Tier is where the
  org sits in the chain; capability is what the principal may do.
- `capabilities` is a UI hint. Frontend navigation/console surfaces use it only to
  show/hide nav and controls — never to make an authorization decision.
- `require_action(...)` on the server is **always** authoritative, regardless of what
  the frontend believed.

### 1.3 The seam

```python
# routes depend only on an Action
current_user: Principal = Depends(require_action(Action.ROLLUP_SNAPSHOT_PUBLISH))
```

```text
route
  -> require_action(action)        # thin FastAPI Depends wrapper (lives in routes/auth.py)
  -> authz engine                  # backend/security/authz.py
  -> resolve_capabilities(principal)
       -> tier / role / org-scope / (phase 2) policy catalog
```

`require_action` resolves the principal, computes its capabilities, and raises 403 if
`action` is not in them. **`resolve_capabilities` is the policy boundary** — in v1 it
returns exactly the current tier mapping so behavior does not change (see PR2). It is
the seam where the phase-2 policy catalog plugs in.

### 1.4 Action catalog (derived from all current call sites)

Namespaced `domain.action`. This is the full enumeration; the **(action × who)**
column is the *current* gate, kept as-is for the behavior-preserving PR2. Cells
marked ⚠ are open policy questions (§1.6), not changes to make in PR2 — **except**
`governance.integrity.verify`, which PR2 changes (see §1.6 and the PR table).

#### 1.4.1 Representation (decided)

The canonical identity of an action is its **dotted lowercase string**
(`rollup_snapshot.publish`). It must be byte-identical in three places: backend code,
the `/me` capabilities array, and the phase-2 policy catalog keys.

- Python: `class Action(str, Enum)` with explicit dotted values.
  **Not** `enum.StrEnum` — the backend runs **Python 3.9** (`backend/Dockerfile`),
  and `StrEnum` is 3.11+. `class Action(str, Enum)` gives the same wire behavior on 3.9
  (members are real `str` instances, so JSON serializes to the dotted string).
  ```python
  class Action(str, Enum):
      ROLLUP_SNAPSHOT_PUBLISH = "rollup_snapshot.publish"
      ANALYSIS_REVIEW_RESOLVE = "analysis_review.resolve"
      # ...
  ```
- **3.9 gotcha:** `str(Action.X)` / f-strings return `"Action.ROLLUP_SNAPSHOT_PUBLISH"`,
  not the value (this differs from 3.11 `StrEnum`). Any code that emits an action onto
  the wire or into the catalog **must use `.value`**.
- The dot is structural, not cosmetic: the phase-2 catalog uses prefixes for grants
  (`rollup_snapshot.*`, `*.read`). Verb vocabulary is therefore fixed now:
  `read`, `list`, `create`, `update`, `delete`, plus domain verbs
  (`submit`, `promote`, `approve`, `reject`, `publish`, `retract`, `supersede`,
  `resolve`, `apply`, `request`, `revoke_approval`, `ready_for_review`, `verify`).

| Action | Route | Current gate |
|---|---|---|
| `auth.register` | POST `/api/auth/register` | public |
| `auth.login` | POST `/api/auth/login` | public |
| `pcf_submission.submit` | POST `/api/pcf/calculate` | tier [1,2] |
| `pcf.status.read` | GET `/api/pcf/status/{month}` | any assigned principal |
| `pcf.dashboard.read` | GET `/api/pcf/dashboard` | any assigned principal ⚠ |
| `pcf.rollup.read` | GET `/api/pcf/rollup/{product_id}` | any assigned principal |
| `accepted_emission.eligibility.read` | GET `/api/accepted-emissions/submissions/{id}/eligibility` | tier 0 |
| `accepted_emission.promote` | POST `/api/accepted-emissions/from-submission/{id}` | tier 0 |
| `analysis_run.list` | GET `/api/analysis-runs` | tier 0 ⚠ |
| `analysis_run.initial_results.read` | GET `/api/analysis-runs/{id}/initial-results` | tier 0 ⚠ |
| `analysis_review.queue.read` | GET `/api/analysis-runs/{id}/review-queue` | tier 0 ⚠ |
| `analysis_review.events.read` | GET `.../review-queue/{qid}/review-events` | tier 0 ⚠ |
| `analysis_review.comparison.read` | GET `.../review-queue/{qid}/comparison` | tier 0 ⚠ |
| `analysis_review.append_event` | POST `.../review-queue/{qid}/review-events` | tier 0 |
| `analysis_review.apply` | POST `.../review-queue/{qid}/apply` | tier 0 |
| `analysis_review.resolve` | POST `.../review-queue/{qid}/resolve` | tier 0 |
| `anomaly.candidate.list` | GET `/api/anomalies/candidates` | tier 0 ⚠ |
| `anomaly.candidate.read` | GET `/api/anomalies/candidates/{id}` | tier 0 ⚠ |
| `anomaly.candidate.evidence.read` | GET `/api/anomalies/candidates/{id}/evidence` | tier 0 ⚠ |
| `x_resolution.task.list` | GET `/api/x-resolution/tasks` | tier 0 ⚠ |
| `x_resolution.task.packet.read` | GET `/api/x-resolution/tasks/{id}/packet` | tier 0 ⚠ |
| `x_resolution.ai_assist.request` | POST `/api/x-resolution/tasks/{id}/ai-assist-requests` | tier 0 |
| `x_resolution.ai_assist.result` | POST `/api/x-resolution/ai-assist-requests/{id}/result` | tier 0 |
| `governance.submission.approve` | POST `/api/governance/approve/{id}` | tier 0 |
| `governance.submission.reject` | POST `/api/governance/reject/{id}` | tier 0 |
| `governance.review_queue.read` | GET `/api/governance/review-queue` (canonical bridge-free read view, `review_queue_read.v2`) | tier 0 ⚠ |
| `governance.review_comparison.read` | GET `/api/governance/review-queue/{id}/comparison` (legacy compatibility route, returns `X-Replaced-By` runtime comparison path) | tier 0 ⚠ |
| `governance.integrity.verify` | GET `/api/governance/verify/{id}` | any assigned principal |
| `rollup_snapshot.create` | POST `/api/rollup-snapshots` | tier 0 |
| `rollup_snapshot.ready_for_review` | POST `/api/rollup-snapshots/{id}/ready-for-review` | tier 0 |
| `rollup_snapshot.approve` | POST `/api/rollup-snapshots/{id}/approve` | tier 0 |
| `rollup_snapshot.revoke_approval` | POST `/api/rollup-snapshots/{id}/revoke-approval` | tier 0 |
| `rollup_snapshot.publish` | POST `/api/rollup-snapshots/{id}/publish` | tier 0 |
| `rollup_snapshot.decision_receipt.read` | GET `/api/rollup-snapshots/{id}/decision-receipt`; GET `/api/rollup-snapshots/{id}/decision-receipts`; GET `/api/rollup-snapshots/{id}/decision-receipts/{receipt_id}/policy-verification` | tier 0 |
| `rollup_snapshot.decision_attempt.read` | GET `/api/rollup-snapshots/{id}/decision-attempts` | tier 0 |
| `rollup_snapshot.decision_evidence.read` | GET `/api/rollup-snapshots/{id}/decision-evidence` | tier 0 |
| `rollup_snapshot.retract` | POST `/api/rollup-snapshots/{id}/retract` | tier 0 |
| `rollup_snapshot.supersede` | POST `/api/rollup-snapshots/{id}/supersede` | tier 0 |

### 1.5 Registration / provisioning contract

> `public register` MUST NOT produce a principal with authority.

- The register request loses `tier_level` and any role field. Client-asserted
  authority is **impossible by contract**, not by policy choice. This closes the
  self-register-Tier-0 hole without building an IdP.
- A new user/company is created in an **unassigned** state: `supply_chain_tier` =
  pending, `roles = []`, `capabilities = []` (or submit-only after assignment).
- **Authority is granted only via the seeder / admin path.** Today
  `backend/services/seeder.py` already creates the Tier-0 org directly
  (`Company(tier_level=0)`), so dev is not locked out. The contract only *names*
  seeder/admin as the legitimate grant surface; the admin grant endpoint itself is
  deferred (not in phase 1).

### 1.6 Open policy questions (do NOT resolve in PR2)

Enumerating actions exposed that the current policy is effectively "everything is
Tier-0 only," including pure reads:

- Should a Tier-1/2 supplier read its **own** analysis runs, review queue, anomaly
  candidates, and X-resolution tasks? Today all are Tier-0-only (⚠ rows). *(phase 2)*
- `pcf.dashboard.read` returns *all companies'* submissions and masks in app code —
  org-scoping belongs in the query, not post-hoc masking. *(phase 2)*

Except for `governance.integrity.verify`, these are ratified when the (action × who)
table is finalized — a phase-2 policy decision, captured here so the gap is not
silently re-buried.

#### `governance.integrity.verify` — decided, fixed in PR2 and narrowed in PR3 follow-up

`GET /api/governance/verify/{id}` is currently **unauthenticated** (the route has no
`current_user` dependency at all). Tamper-evidence that anyone can probe anonymously is
a weak contract, and PR2 is already touching every guard. **Decision: PR2 maps this
action to "any assigned principal" (authenticated, not pending).**

This started as the **one intentional behavior change in PR2** — anonymous callers now
receive 401. The PR3 follow-up narrows that to assigned principals so public-register
pending principals keep `capabilities = []`. PR2 is otherwise strictly
behavior-preserving; this deviation must be called out explicitly in the PR description
and covered by tests (`anonymous → 401`, `pending → 403`). It is *not* a narrower
tier/role decision among assigned principals; any assigned logged-in principal may
verify.

---

## 2. Integrity Commit Contract

### 2.1 Core rule

> A single function defines the bytes that an acceptance commits to. Approve and
> verify call the **same** function. The hash covers the **payload**, never a
> hardcoded constant.

Today `backend/services/governance_service.py` hashes a constant `current_factor`
dict, so `verify_integrity` would report "not tampered" even if `total_tco2eq` or the
activity rows were changed. The contract fixes *what* is hashed.

### 2.2 `IntegrityCommitPayload` v2

Runtime-generated IDs in this payload, such as `analysis_run_id`,
`queue_item_id`, `review_event_id`, and `applied_id`, identify the concrete
runtime execution that produced the acceptance record. They are not intended to
make independently re-running the same input produce the same commit hash.
`pcf_committed_payload.v2` therefore guarantees stored-execution integrity:
once an approval is committed, the stored snapshot can be re-hashed and
compared with `payload_hash_sha256`. It does not guarantee input-level
deterministic reproduction for live runtime executions. Synthetic artifact
generation may keep deterministic IDs separately for replay and fixture
reproducibility.

Applied results in the canonical review trace are ordered by stored
`applied_at`, with `applied_id` only as a tie-breaker, so random runtime IDs do
not become the chronology source for the committed trace.

```json
{
  "schema_version": "pcf_committed_payload.v2",
  "submission": {
    "sub_id": 0,
    "company_id": 0,
    "product_id": 0,
    "reporting_month": "YYYY-MM",
    "submission_type": "ACTIVITY",
    "workflow_status": "ACCEPTED",
    "total_tco2eq": 0.0
  },
  "activity_data": [
    {
      "act_id": 0,
      "raw_input": "",
      "normalized_material": "",
      "raw_input_data": 0.0,
      "total_power": 0.0
    }
  ],
  "applied_factors": { "...": "the EF set actually applied at acceptance" },
  "review_trace": {
    "canonical": {
      "runtime_links": [
        {
          "synthetic_bundle_id": "pcf_runtime",
          "analysis_run_id": "AR-7f3a9c2e4b1d0a55",
          "queue_item_id": "RQ-7f3a9c2e4b1d0a55",
          "initial_result_id": "IAR-7f3a9c2e4b1d0a55"
        }
      ],
      "applied_results": [
        {
          "synthetic_bundle_id": "pcf_runtime",
          "applied_id": "APP-04a1b2c3d4e5f607",
          "review_event_id": "REV-8b7c6d5e4f3a2b10",
          "analysis_run_id": "AR-7f3a9c2e4b1d0a55",
          "queue_item_id": "RQ-7f3a9c2e4b1d0a55",
          "initial_result_id": "IAR-7f3a9c2e4b1d0a55",
          "applied_value": "reviewed value",
          "applied_unit": "",
          "applied_policy": "ACCEPT_INITIAL"
        }
      ]
    },
    "record": {
      "review_events": [
        {
          "synthetic_bundle_id": "pcf_runtime",
          "review_event_id": "REV-8b7c6d5e4f3a2b10",
          "analysis_run_id": "AR-7f3a9c2e4b1d0a55",
          "queue_item_id": "RQ-7f3a9c2e4b1d0a55",
          "action": "APPROVE_SUBMISSION",
          "review_status": "HUMAN_CONFIRMED",
          "resolution_status": "RESOLVED"
        }
      ]
    },
    "legacy_bridge": {
      "validation_log_ids": [1],
      "deprecated": true
    }
  }
}
```

### 2.3 Functions

```python
build_committed_payload(db, submission_id) -> dict   # canonical, sorted keys
canonical_hash(payload) -> str                       # sha256 hex of canonical JSON
verify_stored_snapshot_integrity(audit_trail) -> dict # re-hash stored snapshot_json
verify_live_state_integrity(db, audit_trail, sub_id) -> dict # rebuild current DB state
```

Contract statements:

- `schema_version` is mandatory. Stored-snapshot verification reports it, and
  live-state verification dispatches on it so payload shapes can evolve without
  breaking historical records.
- `committed_at` / `committed_by` are **record metadata, not hashed** — re-verifying a
  record must be stable regardless of when/who runs the check.
- `approve_submission` and the live-state integrity check must both go through
  `build_committed_payload`; neither hand-rolls a payload.

### 2.4 `AuditTrail` = the commit record (B2)

`AuditTrail` (`sub_id` unique) carries the canonical acceptance commit shape:
`snapshot_json`, `applied_ef`, and `payload_hash_sha256`. Approval writes this
record, and integrity verification reads it as the stored authority.

- v2 semantic: **AuditTrail = one canonical acceptance commit record per accepted
  submission.** `snapshot_json` stores the latest committed payload;
  `payload_hash_sha256` stores `canonical_hash(payload)`. Historical v1 payloads
  remain supported by schema-version dispatch during live-state verification.
- Current public `verify_integrity` preserves the live-state compatibility check:
  rebuild the current DB payload and compare it with the stored hash. Stored
  snapshot verification is a separate helper that hashes `snapshot_json` itself.
- `AuditLog` has been retired. Runtime approval writes `AuditTrail` only, and
  the legacy `audit_logs` table is removed by a dedicated migration.
- **Naming tension, resolved explicitly:** the name "Trail" implies append-only, but
  the model is one row per submission. In v1 it is a *commit record*, not a ledger.
  AuditTrail does **not** absorb corrections / retractions / re-acceptance.

### 2.5 Boundary with the future event ledger

The architecture README promises an append-only `GovernanceEvent` that is **not yet
implemented**. That ledger — for corrections, retractions, re-acceptance, and
cross-domain transitions — is a **separate future table**. It attaches *next to*
AuditTrail-as-commit-record, not inside it. Naming the boundary now prevents the two
from colliding later.

---

## 3. Policy Catalog Extension Point (phase 2)

Named here, designed later. The seam in §1.3 (`resolve_capabilities`) and the analysis
review rules already prove the pattern:

- `backend/rules/analysis_review_transitions.json` + a versioned loader
  (`schema_version: analysis_review_transitions.v1`) is the one externalized policy
  today.
- Phase 2 lifts the **rollup snapshot FSM** (currently hardcoded `from_status` /
  `to_status` in `rollup_snapshot_command_service.py`) and the **accepted-emission
  eligibility** rules onto the same `catalog + loader + schema_version` contract, and
  externalizes the **transition graph (guards)**, not just the action→status decision
  table.
- The two existing rule loaders (`backend/services/analysis_review_transition_rules.py`
  and `tools/synthetic_data/review_transition_rules.py`) are consolidated so policy
  does not drift across two homes.

This section is a placeholder commitment, not a v1 design.

---

## Out of scope for phase 1 (deliberate)

- **WORM DB triggers.** The installed trigger source is `backend/database/worm_triggers.py`.
  It covers accepted `submissions`, accepted `activity_data` rows, and append-only
  `audit_trail` records. The legacy `backend/database/triggers.sql` reference has
  been retired; startup trigger installation uses the Python definitions.
- **IdP / invite-based provisioning.** §1.5 only fixes the *contract* (register =
  unprivileged). Whether authority is granted via IdP, invite, or admin console is a
  later decision.

---

## PR order

| PR | Scope |
|---|---|
| **PR1** | This document. |
| **PR2** | `class Action(str, Enum)` (§1.4.1) + `require_action` seam in `backend/security/authz.py`; convert **all 25 call sites**, behavior-preserving (`resolve_capabilities` v1 = current tier mapping). `routes/auth.py` keeps only the `Depends` wrapper. **One intentional exception:** `governance.integrity.verify` now requires authentication (anonymous → 401), called out in the PR description with an `anonymous → 401` test. |
| **PR3** | `register` drops `tier_level`/role → pending principal; seeder/admin remains the grant path. Tests assert a client-sent tier is ignored and public registration receives no submit/read capability. |
| **PR4** | `build_committed_payload` v1 + `canonical_hash`; `approve` and `verify` share it; write `AuditTrail`; deprecate `AuditLog`. |
| **PR5** | `GET /api/auth/me`; migrate frontend to capability hints; **then** slim the token (order fixed). |
| **phase 2** | Policy catalog: rollup FSM + eligibility onto `catalog + loader + schema_version`; externalize the transition graph; consolidate the two rule loaders. |
