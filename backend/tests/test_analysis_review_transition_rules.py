from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from services.analysis_review_transition_rules import (
    DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH,
    load_analysis_review_transition_rules,
)


def test_loads_default_analysis_review_transition_rules_from_json_catalog():
    payload = json.loads(DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH.read_text(encoding="utf-8"))
    rules = load_analysis_review_transition_rules()

    assert payload["schema_version"] == "analysis_review_transitions.v1"
    assert DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH.name == "analysis_review_transitions.json"
    assert rules["REQUEST_EVIDENCE"].review_status == "NEEDS_EVIDENCE"
    assert rules["REQUEST_EVIDENCE"].resolution_status == "RFI_PENDING"
    assert rules["REQUEST_EVIDENCE"].allows_applied_result is False
    assert rules["ACCEPT_PROXY"].allows_applied_result is True


def test_rejects_duplicate_analysis_review_actions_in_rule_catalog(tmp_path):
    rules_path = tmp_path / "analysis_review_transitions.json"
    rules_path.write_text(
        json.dumps(
            {
                "schema_version": "analysis_review_transitions.v1",
                "rules": [
                    {
                        "action": "REQUEST_EVIDENCE",
                        "review_status": "NEEDS_EVIDENCE",
                        "resolution_status": "RFI_PENDING",
                        "allows_applied_result": False,
                    },
                    {
                        "action": "request_evidence",
                        "review_status": "NEEDS_EVIDENCE",
                        "resolution_status": "RFI_PENDING",
                        "allows_applied_result": False,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    try:
        load_analysis_review_transition_rules(rules_path)
    except ValueError as exc:
        assert "duplicate analysis review action rule: REQUEST_EVIDENCE" in str(exc)
    else:
        raise AssertionError("expected duplicate action rule to be rejected")
