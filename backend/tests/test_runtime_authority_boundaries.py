from __future__ import annotations

import ast
import re
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATION_LOG_BRIDGE_DOC = REPO_ROOT / "docs" / "architecture" / "validation-log-bridge-retirement.md"
AUTHORITY_CONTRACTS_DOC = REPO_ROOT / "docs" / "architecture" / "authority-contracts.md"
REVIEW_RUNTIME_CONTEXT_DOC = REPO_ROOT / "docs" / "architecture" / "review-runtime-context.md"
REVIEW_QUEUE_PROJECTION_CONTRACT_DOC = (
    REPO_ROOT / "docs" / "architecture" / "review-queue-projection-contract.md"
)
REVIEW_TRACE_IDENTITY_PLAN_DOC = (
    REPO_ROOT
    / "docs"
    / "superpowers"
    / "plans"
    / "2026-06-03-review-trace-identity-contract.md"
)

# Legacy flat review queue projection is now fixture/compatibility-only.
# Non-test backend callers must not depend on that bridge projection API.
ALLOWED_VALIDATION_LOG_BRIDGE_CONSUMERS: set[str] = set()
ALLOWED_VALIDATION_LOG_PAYLOAD_FILES = {
    "backend/services/review_queue_projection_service.py",
    "backend/services/review_queue_service.py",
    "backend/services/synthetic_seed_importer.py",
}
ALLOWED_VALIDATION_LOG_STATUS_FILES = {
    "backend/services/review_queue_projection_service.py",
}
ALLOWED_VALIDATION_LOG_MODEL_IMPORT_FILES = {
    "backend/services/review_queue_projection_service.py",
    "backend/services/review_queue_service.py",
    "backend/services/review_runtime_context_service.py",
    "backend/services/synthetic_seed_importer.py",
    "backend/services/x_resolution_service.py",
}
ALLOWED_REVIEW_RUNTIME_LINK_STORAGE_FILES = {
    "backend/services/analysis_runtime_service.py",
    "backend/services/review_context_artifact_importer.py",
    "backend/services/review_runtime_context_service.py",
}
ALLOWED_REVIEW_QUEUE_PROJECTION_LEGACY_ADAPTER_CALLERS: set[str] = set()


def test_validation_log_bridge_projection_has_explicit_consumer_allowlist():
    offenders = []
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith("backend/tests/"):
            continue
        text = path.read_text(encoding="utf-8")
        if "ReviewQueueService.legacy_flat_from_validation_log(" not in text:
            continue
        if rel_path not in ALLOWED_VALIDATION_LOG_BRIDGE_CONSUMERS:
            offenders.append(rel_path)

    assert offenders == []


def test_review_queue_legacy_bulk_adapter_has_no_live_backend_callers():
    offenders = []
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith("backend/tests/"):
            continue
        text = path.read_text(encoding="utf-8")
        if "ReviewQueueService.list_legacy_review_items(" in text:
            offenders.append(rel_path)

    assert offenders == []


def test_review_queue_projection_legacy_adapter_has_no_live_backend_callers():
    offenders = []
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith("backend/tests/"):
            continue
        if rel_path == "backend/services/review_queue_projection_service.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "ReviewQueueProjectionService.legacy_flat_from_validation_log(" not in text:
            continue
        if rel_path not in ALLOWED_REVIEW_QUEUE_PROJECTION_LEGACY_ADAPTER_CALLERS:
            offenders.append(rel_path)

    assert offenders == []


def test_review_queue_projection_from_validation_log_has_no_direct_backend_callers():
    offenders = []
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith("backend/tests/"):
            continue
        if rel_path == "backend/services/review_queue_projection_service.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "ReviewQueueProjectionService.from_validation_log(" in text:
            offenders.append(rel_path)

    assert offenders == []


def test_validation_log_model_imports_have_explicit_owner_allowlist():
    offenders = []
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith(("backend/tests/", "backend/alembic/")):
            continue
        if rel_path == "backend/database/models.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel_path)
        imports_validation_log = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "database.models"
            and any(alias.name == "ValidationLog" for alias in node.names)
            for node in ast.walk(tree)
        )
        if not imports_validation_log:
            continue
        if rel_path not in ALLOWED_VALIDATION_LOG_MODEL_IMPORT_FILES:
            offenders.append(rel_path)

    assert offenders == []


def test_validation_log_bridge_retirement_doc_lists_legacy_adapter_allowed_consumers():
    text = VALIDATION_LOG_BRIDGE_DOC.read_text(encoding="utf-8")

    expected_entries = {
        "Legacy adapter allowed consumer registry",
        "Legacy flat `ReviewQueueService` facade is retired.",
        "`ReviewQueueProjectionService.from_validation_log()`",
        "`ReviewQueueProjectionService.legacy_flat_from_validation_log()`",
        "No live route, authority service, accepted-emission service, X Resolution service, or frontend component may call these adapters.",
        "Delete this registry when the projection-level legacy adapter and legacy review-item id compatibility route are retired.",
    }
    missing = sorted(entry for entry in expected_entries if entry not in text)

    assert missing == []


def test_validation_log_bridge_retirement_doc_lists_direct_model_access_registry():
    text = VALIDATION_LOG_BRIDGE_DOC.read_text(encoding="utf-8")

    expected_entries = {
        "ValidationLog direct model access registry",
        "This registry is the only non-test backend model import allowlist for `ValidationLog`.",
        "Adding another backend file that imports `ValidationLog` must update this table and the boundary test in the same PR.",
        "backend/services/review_queue_projection_service.py",
        "backend/services/review_queue_service.py",
        "backend/services/review_runtime_context_service.py",
        "backend/services/synthetic_seed_importer.py",
        "backend/services/x_resolution_service.py",
    }
    missing = sorted(entry for entry in expected_entries if entry not in text)

    assert missing == []


def test_validation_log_payload_access_has_explicit_owner_allowlist():
    offenders = []
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith(("backend/tests/", "backend/alembic/")):
            continue
        if rel_path == "backend/database/models.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "rfi_template_draft" not in text:
            continue
        if rel_path not in ALLOWED_VALIDATION_LOG_PAYLOAD_FILES:
            offenders.append(rel_path)

    assert offenders == []


def test_validation_log_status_is_only_read_by_bridge_projection_owner():
    offenders = []
    status_pattern = re.compile(r"\blog\.status\b|ValidationLog\.status")
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith(("backend/tests/", "backend/alembic/")):
            continue
        if rel_path == "backend/database/models.py":
            continue
        text = path.read_text(encoding="utf-8")
        if status_pattern.search(text) is None:
            continue
        if rel_path not in ALLOWED_VALIDATION_LOG_STATUS_FILES:
            offenders.append(rel_path)

    assert offenders == []


def test_validation_log_bridge_retirement_doc_maps_current_consumers():
    text = VALIDATION_LOG_BRIDGE_DOC.read_text(encoding="utf-8")

    expected_entries = {
        "backend/services/review_queue_projection_service.py",
        "backend/services/review_queue_service.py",
        "backend/services/x_resolution_service.py",
        "backend/routes/governance.py",
        "backend/services/governance_service.py",
        "backend/services/accepted_emission_eligibility_service.py",
        "backend/services/integrity_commit_service.py",
        "backend/services/synthetic_seed_importer.py",
        "ReviewRuntimeContextService",
        "review-runtime-context.md",
        "review-queue-projection-contract.md",
        "SubmissionAnalysisQueueLink",
        "XResolutionTask.input_snapshot_json",
    }
    missing = sorted(entry for entry in expected_entries if entry not in text)

    assert missing == []


def test_accepted_emission_eligibility_uses_review_runtime_context_boundary():
    text = (
        REPO_ROOT / "backend" / "services" / "accepted_emission_eligibility_service.py"
    ).read_text(encoding="utf-8")

    assert "ReviewRuntimeContextService" in text
    assert "ValidationLog" not in text
    assert "_linked_validation_logs" not in text


def test_governance_link_consumers_use_review_runtime_context_boundary():
    checked_paths = [
        REPO_ROOT / "backend" / "services" / "governance_service.py",
        REPO_ROOT / "backend" / "routes" / "governance.py",
    ]

    for path in checked_paths:
        text = path.read_text(encoding="utf-8")
        assert "ReviewRuntimeContextService" in text
        assert "ValidationLog" not in text
        assert "_linked_validation_logs" not in text


def test_governance_legacy_comparison_route_reuses_runtime_comparison_action():
    route_text = (REPO_ROOT / "backend" / "routes" / "governance.py").read_text(encoding="utf-8")
    read_view_text = (
        REPO_ROOT / "backend" / "services" / "review_queue_read_view_service.py"
    ).read_text(encoding="utf-8")

    assert "ReviewQueueReadViewService.comparison_action(" in route_text
    assert "replacement_disabled_reason" in route_text
    assert "def comparison_url(" in read_view_text
    assert "def comparison_action(" in read_view_text
    assert 'f"/api/analysis-runs/{context.link.analysis_run_id}"' not in route_text


def test_review_queue_runtime_projection_uses_review_runtime_context_boundary():
    queue_service_text = (REPO_ROOT / "backend" / "services" / "review_queue_service.py").read_text(
        encoding="utf-8"
    )
    projection_service_text = (
        REPO_ROOT / "backend" / "services" / "review_queue_projection_service.py"
    ).read_text(encoding="utf-8")

    assert "ReviewQueueProjectionService.legacy_flat_from_validation_log" not in queue_service_text
    assert "ReviewRuntimeContextService.get_legacy_review_item_context" in projection_service_text
    assert "def legacy_flat_from_validation_log(" in projection_service_text
    assert "ReviewRuntimeLink" in projection_service_text
    assert "bundle_id=runtime_link.synthetic_bundle_id" in projection_service_text
    assert "_runtime_review_projection(db, log)" not in queue_service_text
    assert "_runtime_review_projection(db, log)" not in projection_service_text


def test_review_queue_service_legacy_flat_facade_is_retired():
    queue_service_text = (REPO_ROOT / "backend" / "services" / "review_queue_service.py").read_text(
        encoding="utf-8"
    )
    projection_contract_text = REVIEW_QUEUE_PROJECTION_CONTRACT_DOC.read_text(encoding="utf-8")

    assert "def legacy_flat_from_validation_log(" not in queue_service_text
    assert "def from_validation_log(" not in queue_service_text
    assert "def list_legacy_review_items(" not in queue_service_text
    assert "def list_review_items(" not in queue_service_text
    assert "`ReviewQueueService.legacy_flat_from_validation_log()`" not in projection_contract_text
    assert "`ReviewQueueService.list_legacy_review_items()`" not in projection_contract_text
    assert "`ReviewQueueProjectionService.legacy_flat_from_validation_log()`" in projection_contract_text


def test_integrity_review_trace_uses_review_runtime_context_boundary():
    text = (REPO_ROOT / "backend" / "services" / "integrity_commit_service.py").read_text(
        encoding="utf-8"
    )

    assert "ReviewRuntimeContextService" in text
    assert "ValidationLog" not in text
    assert "SubmissionAnalysisQueueLink" not in text


def test_pcf_x_resolution_task_creation_uses_review_items_not_bridge_logs():
    text = (REPO_ROOT / "backend" / "services" / "pcf_submission_command_service.py").read_text(
        encoding="utf-8"
    )

    assert "create_material_tasks_for_review_items" in text
    assert "create_material_tasks_for_validation_logs" not in text


def test_pcf_company_visibility_policy_stays_behind_scope_helper():
    route_text = (REPO_ROOT / "backend" / "routes" / "pcf.py").read_text(encoding="utf-8")
    helper_text = (
        REPO_ROOT / "backend" / "security" / "company_visibility.py"
    ).read_text(encoding="utf-8")

    assert "scope_company_owned_query_v1" in route_text
    assert "_can_view_all_pcf_data" not in route_text
    assert 'getattr(company, "tier_level"' not in route_text
    assert "Temporary company visibility v1" in helper_text
    assert "role and multi-tier object-scope scenarios are not modeled yet" in helper_text


def test_x_resolution_packet_reads_require_stored_snapshots():
    text = (REPO_ROOT / "backend" / "services" / "x_resolution_service.py").read_text(
        encoding="utf-8"
    )

    assert "stored_packet_input_snapshot" in text
    assert "ReviewQueueService.legacy_flat_from_validation_log" not in text
    assert "ReviewQueueService.from_validation_log" not in text


def test_submission_analysis_queue_link_storage_stays_behind_context_boundary():
    offenders = []
    for path in (REPO_ROOT / "backend").rglob("*.py"):
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        if rel_path.startswith(("backend/tests/", "backend/alembic/")):
            continue
        if rel_path == "backend/database/models.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "SubmissionAnalysisQueueLink" not in text:
            continue
        if rel_path not in ALLOWED_REVIEW_RUNTIME_LINK_STORAGE_FILES:
            offenders.append(rel_path)

    assert offenders == []


def test_review_runtime_context_doc_defines_boundary_not_authority():
    text = REVIEW_RUNTIME_CONTEXT_DOC.read_text(encoding="utf-8")

    expected_entries = {
        "ReviewRuntimeContextService",
        "ValidationLog-backed link lookup",
        "ReviewRuntimeLink[]",
        "must not",
        "decide accepted-emission eligibility",
        "parse `rfi_template_draft` for link-only consumers",
    }
    missing = sorted(entry for entry in expected_entries if entry not in text)

    assert missing == []


def test_synthetic_validation_logs_are_documented_as_legacy_bridge_fixtures():
    expected_doc_entries = {
        "docs/architecture/synthetic-db-seed-contract.md": (
            "validation_logs.csv",
            "legacy review queue projection and fallback compatibility",
            "SubmissionAnalysisQueueLink",
            "Legacy CSV helper scope",
            "`import_synthetic_artifact_bundle()` is the default backend import CLI path",
            "manifest-declared `artifacts/db_seed/*.jsonl` rows are canonical for artifact-bundle import",
            "`exports/db_seed/*.csv` is the generated compatibility path",
            "`import_synthetic_seed_run()` reads generated CSV compatibility rows from `exports/db_seed/*.csv` first",
            "Historical `db_seed/*.csv` fallback exists only for older bundles and direct-helper compatibility tests.",
        ),
        "docs/architecture/anomaly-dataset-contract.md": (
            "legacy bridge/projection fixture",
            "review_context/submission_analysis_queue_links.csv",
        ),
        "docs/architecture/injection-batch-pipeline.md": (
            "legacy bridge/display fixture",
            "review_context/` is the runtime association projection",
        ),
        "docs/architecture/validation-log-bridge-retirement.md": (
            "validation_logs.csv` rows as legacy bridge/projection fixtures",
            "rather than\nreview authority",
        ),
        "docs/superpowers/plans/2026-06-04-synthetic-generator-runtime-authority-gaps.md": (
            "G1 through G5 are complete",
            "Artifact-bundle DB seed import now uses manifest-declared JSONL artifacts",
            "`ValidationLog` generated rows are legacy bridge/projection fixtures, not authority",
            "CSV export migration status: complete.",
        ),
    }

    missing: dict[str, list[str]] = {}
    for relative_path, expected_entries in expected_doc_entries.items():
        text = (REPO_ROOT / relative_path).read_text(encoding="utf-8")
        missing_entries = [entry for entry in expected_entries if entry not in text]
        if missing_entries:
            missing[relative_path] = missing_entries

    assert missing == {}


def test_review_queue_projection_contract_defines_projection_not_authority():
    text = REVIEW_QUEUE_PROJECTION_CONTRACT_DOC.read_text(encoding="utf-8")
    readme_text = (REPO_ROOT / "docs" / "architecture" / "README.md").read_text(
        encoding="utf-8"
    )

    expected_entries = {
        "Review Queue Projection Contract",
        "projection contract",
        "identity",
        "runtime_ref",
        "target",
        "observation",
        "runtime_status",
        "legacy_bridge",
        "projection_meta",
        "ValidationLog.status` may appear only under `legacy_bridge`",
        "Trace Identity Boundary",
        "Observation Source Boundary",
        "pcf_committed_payload.v2",
        "legacy_bridge",
        "AnalysisAppliedResult.review_event_id",
        "Do not reintroduce `/api/governance/review-queue-v2` as a permanent route suffix",
        "Do not treat frontend component fields as the source of truth",
        "Do not define or migrate `integrity_commit_service` committed payload trace",
        "Do not choose the final replacement source for `observation` payloads",
    }
    missing = sorted(entry for entry in expected_entries if entry not in text)

    assert missing == []
    assert "review-queue-projection-contract.md" in readme_text


def test_review_queue_canonical_contract_is_bridge_free():
    text = REVIEW_QUEUE_PROJECTION_CONTRACT_DOC.read_text(encoding="utf-8")

    expected_entries = {
        "/api/governance/review-queue",
        "canonical endpoint",
        "must not expose `legacy_bridge`",
        "must not expose `bridge_status`",
        "review_queue_read.v2",
        "must not reintroduce `/api/governance/review-queue-v2`",
    }
    missing = sorted(entry for entry in expected_entries if entry not in text)

    assert missing == []


def test_review_queue_read_view_service_does_not_read_legacy_payload_source():
    read_view_text = (
        REPO_ROOT / "backend" / "services" / "review_queue_read_view_service.py"
    ).read_text(encoding="utf-8")
    projection_contract_text = REVIEW_QUEUE_PROJECTION_CONTRACT_DOC.read_text(encoding="utf-8")

    forbidden_entries = {
        "ValidationLog",
        "ReviewQueueService",
        "rfi_template_draft",
        "legacy_flat_from_validation_log",
        "list_legacy_review_items",
        "legacy_bridge",
    }
    leaked_entries = sorted(entry for entry in forbidden_entries if entry in read_view_text)

    assert leaked_entries == []
    assert "ReviewRuntimeContextService.list_all_runtime_links" in read_view_text
    assert "ReviewQueueProjectionService.from_runtime_link" in read_view_text
    assert (
        "Route-facing read view observation must not read `ValidationLog.rfi_template_draft` "
        "or legacy flat adapters."
    ) in projection_contract_text


def test_review_queue_canonical_promotion_progress_is_documented():
    projection_text = REVIEW_QUEUE_PROJECTION_CONTRACT_DOC.read_text(encoding="utf-8")
    bridge_text = VALIDATION_LOG_BRIDGE_DOC.read_text(encoding="utf-8")

    expected_entries = {
        "The current `/api/governance/review-queue` response follows the\nbridge-free read view contract.",
        "Done; `/api/governance/review-queue` now returns the bridge-free read view.",
        "The temporary `-v2` route suffix has been removed.",
        "Do not reintroduce `/api/governance/review-queue-v2` as a permanent route suffix",
    }
    combined_text = f"{projection_text}\n{bridge_text}"
    missing = sorted(entry for entry in expected_entries if entry not in combined_text)

    assert missing == []


def test_authority_contract_lists_canonical_review_queue_contract():
    text = AUTHORITY_CONTRACTS_DOC.read_text(encoding="utf-8")

    expected_entries = {
        "`governance.review_queue.read`",
        "GET `/api/governance/review-queue`",
        "canonical bridge-free read view",
        "review_queue_read.v2",
    }
    missing = sorted(entry for entry in expected_entries if entry not in text)

    assert missing == []
    assert "GET `/api/governance/review-queue-v2`" not in text
    assert "transitional v2 read view" not in text


def test_review_trace_identity_plan_is_linked_from_projection_and_transition_docs():
    projection_text = REVIEW_QUEUE_PROJECTION_CONTRACT_DOC.read_text(encoding="utf-8")
    transition_text = (
        REPO_ROOT / "docs" / "architecture" / "runtime-authority-transition-plan.md"
    ).read_text(encoding="utf-8")
    bridge_text = VALIDATION_LOG_BRIDGE_DOC.read_text(encoding="utf-8")
    plan_text = REVIEW_TRACE_IDENTITY_PLAN_DOC.read_text(encoding="utf-8")

    expected_plan_entries = {
        "Review Trace Identity Contract Plan",
        "projection contracts do not solve integrity trace identity",
        "Current public `GovernanceService.verify_integrity()` preserves the legacy live-state",
        "verify_stored_snapshot_integrity",
        "pcf_committed_payload.v1",
        "review_trace.validation_log_ids",
        "AnalysisAppliedResult.review_event_id",
        "Do not infer historical `review_event_id` linkage",
    }
    missing = sorted(entry for entry in expected_plan_entries if entry not in plan_text)

    assert missing == []
    assert "2026-06-03-review-trace-identity-contract.md" in projection_text
    assert "2026-06-03-review-trace-identity-contract.md" in transition_text
    assert "2026-06-03-review-trace-identity-contract.md" in bridge_text


def test_analysis_runtime_route_module_does_not_import_artifact_replay_service():
    text = (REPO_ROOT / "backend" / "routes" / "analysis_runs.py").read_text(encoding="utf-8")

    assert "services.analysis_artifact_service" not in text
    assert "AnalysisArtifactService" not in text
    assert "replay_router" not in text
    assert "/api/replay/analysis-runs" not in text


def test_analysis_replay_route_module_owns_artifact_replay_surface():
    text = (REPO_ROOT / "backend" / "routes" / "analysis_replay.py").read_text(encoding="utf-8")

    assert 'APIRouter(prefix="/api/replay/analysis-runs"' in text
    assert "services.analysis_artifact_service" in text
    assert "AnalysisArtifactService" in text


def test_audit_log_model_is_retired_from_runtime_metadata():
    models_text = (REPO_ROOT / "backend" / "database" / "models.py").read_text(encoding="utf-8")
    governance_text = (REPO_ROOT / "backend" / "services" / "governance_service.py").read_text(encoding="utf-8")

    assert "class AuditLog" not in models_text
    assert 'relationship("AuditLog"' not in models_text
    assert "AuditLog" not in governance_text
