from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


ANALYSIS_REVIEW_TRANSITION_RULES_PATH_ENV = "ANALYSIS_REVIEW_TRANSITION_RULES_PATH"
ANALYSIS_REVIEW_TRANSITION_SCHEMA_VERSION = "analysis_review_transitions.v1"
DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH = (
    Path(__file__).resolve().parents[1] / "rules" / "analysis_review_transitions.json"
)


@dataclass(frozen=True)
class AnalysisReviewTransitionRule:
    action: str
    review_status: str
    resolution_status: str
    allows_applied_result: bool


def load_analysis_review_transition_rules(
    path: str | Path | None = None,
) -> dict[str, AnalysisReviewTransitionRule]:
    resolved_path = Path(
        path
        or os.getenv(ANALYSIS_REVIEW_TRANSITION_RULES_PATH_ENV)
        or DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH
    )
    payload = json.loads(resolved_path.read_text(encoding="utf-8"))

    schema_version = payload.get("schema_version")
    if schema_version != ANALYSIS_REVIEW_TRANSITION_SCHEMA_VERSION:
        raise ValueError(
            "unsupported analysis review transition schema_version: "
            f"{schema_version}"
        )

    raw_rules = payload.get("rules")
    if not isinstance(raw_rules, list):
        raise ValueError("analysis review transition catalog must contain a rules list")

    rules: dict[str, AnalysisReviewTransitionRule] = {}
    for raw_rule in raw_rules:
        if not isinstance(raw_rule, dict):
            raise ValueError("analysis review transition rule must be an object")
        rule = _parse_transition_rule(raw_rule)
        if rule.action in rules:
            raise ValueError(f"duplicate analysis review action rule: {rule.action}")
        rules[rule.action] = rule
    return rules


def _parse_transition_rule(raw_rule: dict[str, object]) -> AnalysisReviewTransitionRule:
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

    return AnalysisReviewTransitionRule(
        action=str(raw_rule["action"]).upper(),
        review_status=str(raw_rule["review_status"]),
        resolution_status=str(raw_rule["resolution_status"]),
        allows_applied_result=allows_applied_result,
    )
