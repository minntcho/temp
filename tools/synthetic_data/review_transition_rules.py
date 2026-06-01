from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


ANALYSIS_REVIEW_TRANSITION_RULES_PATH_ENV = "ANALYSIS_REVIEW_TRANSITION_RULES_PATH"
ANALYSIS_REVIEW_TRANSITION_SCHEMA_VERSION = "analysis_review_transitions.v1"
DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH = (
    Path(__file__).resolve().parents[2] / "backend" / "rules" / "analysis_review_transitions.json"
)


@dataclass(frozen=True)
class ReviewTransitionRule:
    rule_id: str
    action: str
    review_status: str
    resolution_status: str
    allows_applied_result: bool


@dataclass(frozen=True)
class ReviewTransitionScenario:
    scenario_id: str
    expected_valid: bool
    expected_error_contains: str
    review_event: dict[str, str]
    applied_result: dict[str, str] | None


def load_review_transition_rules(path: str | Path | None = None) -> dict[str, ReviewTransitionRule]:
    resolved_path = Path(
        path
        or os.getenv(ANALYSIS_REVIEW_TRANSITION_RULES_PATH_ENV)
        or DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH
    )
    payload = json.loads(resolved_path.read_text(encoding="utf-8"))

    schema_version = payload.get("schema_version")
    if schema_version != ANALYSIS_REVIEW_TRANSITION_SCHEMA_VERSION:
        raise ValueError(f"unsupported analysis review transition schema_version: {schema_version}")

    raw_rules = payload.get("rules")
    if not isinstance(raw_rules, list):
        raise ValueError("analysis review transition catalog must contain a rules list")

    rules: dict[str, ReviewTransitionRule] = {}
    for raw_rule in raw_rules:
        if not isinstance(raw_rule, dict):
            raise ValueError("analysis review transition rule must be an object")
        rule = _parse_transition_rule(raw_rule)
        if rule.action in rules:
            raise ValueError(f"duplicate analysis review action rule: {rule.action}")
        rules[rule.action] = rule
    return rules


def build_review_transition_scenarios(
    *,
    rules: dict[str, ReviewTransitionRule],
    analysis_run_id: str,
    queue_item_id: str,
    initial_result_id: str,
    created_at: str,
    reviewer_id: str = "synthetic-generator@local",
    applied_value: str = "12300",
    applied_unit: str = "kWh",
    actions: Iterable[str] | None = None,
) -> list[ReviewTransitionScenario]:
    selected_actions = [action.upper() for action in actions] if actions is not None else sorted(rules)
    scenarios: list[ReviewTransitionScenario] = []

    for action in selected_actions:
        rule = rules[action]
        scenarios.append(
            ReviewTransitionScenario(
                scenario_id=f"{rule.action}.valid",
                expected_valid=True,
                expected_error_contains="",
                review_event=_build_review_event(
                    action=rule.action,
                    analysis_run_id=analysis_run_id,
                    queue_item_id=queue_item_id,
                    reviewer_id=reviewer_id,
                    review_status=rule.review_status,
                    resolution_status=rule.resolution_status,
                    review_reason=f"{rule.action.lower()}_valid",
                    comment="valid transition generated from rule catalog",
                    created_at=created_at,
                ),
                applied_result=_build_applied_result(
                    initial_result_id=initial_result_id,
                    analysis_run_id=analysis_run_id,
                    queue_item_id=queue_item_id,
                    action=rule.action,
                    applied_by=reviewer_id,
                    applied_at=created_at,
                    applied_value=applied_value,
                    applied_unit=applied_unit,
                )
                if rule.allows_applied_result
                else None,
            )
        )

        invalid_resolution_status = "RESOLVED" if rule.resolution_status != "RESOLVED" else "RFI_PENDING"
        scenarios.append(
            ReviewTransitionScenario(
                scenario_id=f"{rule.action}.invalid_status",
                expected_valid=False,
                expected_error_contains=(
                    f"{rule.action} requires {rule.review_status}/{rule.resolution_status}"
                ),
                review_event=_build_review_event(
                    action=rule.action,
                    analysis_run_id=analysis_run_id,
                    queue_item_id=queue_item_id,
                    reviewer_id=reviewer_id,
                    review_status=rule.review_status,
                    resolution_status=invalid_resolution_status,
                    review_reason=f"{rule.action.lower()}_invalid_status",
                    comment="invalid status transition generated from rule catalog",
                    created_at=created_at,
                ),
                applied_result=None,
            )
        )

        if not rule.allows_applied_result:
            scenarios.append(
                ReviewTransitionScenario(
                    scenario_id=f"{rule.action}.forbidden_applied_result",
                    expected_valid=False,
                    expected_error_contains=f"{rule.action} does not allow applied result",
                    review_event=_build_review_event(
                        action=rule.action,
                        analysis_run_id=analysis_run_id,
                        queue_item_id=queue_item_id,
                        reviewer_id=reviewer_id,
                        review_status=rule.review_status,
                        resolution_status=rule.resolution_status,
                        review_reason=f"{rule.action.lower()}_forbidden_apply",
                        comment="forbidden applied result generated from rule catalog",
                        created_at=created_at,
                    ),
                    applied_result=_build_applied_result(
                        initial_result_id=initial_result_id,
                        analysis_run_id=analysis_run_id,
                        queue_item_id=queue_item_id,
                        action=rule.action,
                        applied_by=reviewer_id,
                        applied_at=created_at,
                        applied_value=applied_value,
                        applied_unit=applied_unit,
                    ),
                )
            )

    return scenarios


def _parse_transition_rule(raw_rule: dict[str, object]) -> ReviewTransitionRule:
    missing = [
        field
        for field in ("action", "review_status", "resolution_status", "allows_applied_result")
        if field not in raw_rule
    ]
    if missing:
        raise ValueError(f"analysis review transition rule missing fields: {', '.join(missing)}")

    allows_applied_result = raw_rule["allows_applied_result"]
    if not isinstance(allows_applied_result, bool):
        raise ValueError("analysis review transition allows_applied_result must be boolean")

    action = str(raw_rule["action"]).upper()
    return ReviewTransitionRule(
        rule_id=str(raw_rule.get("rule_id") or action),
        action=action,
        review_status=str(raw_rule["review_status"]),
        resolution_status=str(raw_rule["resolution_status"]),
        allows_applied_result=allows_applied_result,
    )


def _build_review_event(
    *,
    action: str,
    analysis_run_id: str,
    queue_item_id: str,
    reviewer_id: str,
    review_status: str,
    resolution_status: str,
    review_reason: str,
    comment: str,
    created_at: str,
) -> dict[str, str]:
    return {
        "analysis_run_id": analysis_run_id,
        "queue_item_id": queue_item_id,
        "reviewer_id": reviewer_id,
        "action": action,
        "review_status": review_status,
        "resolution_status": resolution_status,
        "review_reason": review_reason,
        "comment": comment,
        "created_at": created_at,
    }


def _build_applied_result(
    *,
    initial_result_id: str,
    analysis_run_id: str,
    queue_item_id: str,
    action: str,
    applied_by: str,
    applied_at: str,
    applied_value: str,
    applied_unit: str,
) -> dict[str, str]:
    return {
        "analysis_run_id": analysis_run_id,
        "queue_item_id": queue_item_id,
        "initial_result_id": initial_result_id,
        "applied_value": applied_value,
        "applied_unit": applied_unit,
        "applied_policy": action,
        "applied_by": applied_by,
        "applied_at": applied_at,
    }
