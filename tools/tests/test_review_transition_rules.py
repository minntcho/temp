from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from tools.synthetic_data.review_transition_rules import (
    DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH,
    build_review_transition_scenarios,
    load_review_transition_rules,
)


class ReviewTransitionRulesTest(unittest.TestCase):
    def test_loads_review_transition_rules_without_backend_service_imports(self) -> None:
        rules = load_review_transition_rules()

        self.assertNotIn("services.analysis_review_transition_rules", sys.modules)
        self.assertTrue(DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH.exists())
        self.assertEqual(DEFAULT_ANALYSIS_REVIEW_TRANSITION_RULES_PATH.name, "analysis_review_transitions.json")
        self.assertEqual(rules["REQUEST_EVIDENCE"].review_status, "NEEDS_EVIDENCE")
        self.assertEqual(rules["REQUEST_EVIDENCE"].resolution_status, "RFI_PENDING")
        self.assertFalse(rules["REQUEST_EVIDENCE"].allows_applied_result)
        self.assertTrue(rules["ACCEPT_PROXY"].allows_applied_result)

    def test_builds_valid_and_invalid_review_transition_scenarios_from_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            rules_path = Path(tmpdir) / "analysis_review_transitions.json"
            rules_path.write_text(
                json.dumps(
                    {
                        "schema_version": "analysis_review_transitions.v1",
                        "rules": [
                            {
                                "rule_id": "ART-REQUEST-EVIDENCE",
                                "action": "REQUEST_EVIDENCE",
                                "review_status": "NEEDS_EVIDENCE",
                                "resolution_status": "RFI_PENDING",
                                "allows_applied_result": False,
                            },
                            {
                                "rule_id": "ART-ACCEPT-PROXY",
                                "action": "ACCEPT_PROXY",
                                "review_status": "ACCEPTED_EXCEPTION",
                                "resolution_status": "RESOLVED",
                                "allows_applied_result": True,
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            rules = load_review_transition_rules(rules_path)

        scenarios = build_review_transition_scenarios(
            rules=rules,
            analysis_run_id="AR-0002",
            queue_item_id="RQ-0005",
            initial_result_id="IAR-0006",
            created_at="2026-06-01T10:15:00",
        )
        by_id = {scenario.scenario_id: scenario for scenario in scenarios}

        valid_rfi = by_id["REQUEST_EVIDENCE.valid"]
        self.assertTrue(valid_rfi.expected_valid)
        self.assertEqual(valid_rfi.review_event["resolution_status"], "RFI_PENDING")
        self.assertIsNone(valid_rfi.applied_result)

        invalid_rfi = by_id["REQUEST_EVIDENCE.invalid_status"]
        self.assertFalse(invalid_rfi.expected_valid)
        self.assertEqual(invalid_rfi.review_event["resolution_status"], "RESOLVED")
        self.assertIn("REQUEST_EVIDENCE requires NEEDS_EVIDENCE/RFI_PENDING", invalid_rfi.expected_error_contains)

        forbidden_apply = by_id["REQUEST_EVIDENCE.forbidden_applied_result"]
        self.assertFalse(forbidden_apply.expected_valid)
        self.assertEqual(forbidden_apply.review_event["resolution_status"], "RFI_PENDING")
        self.assertIsNotNone(forbidden_apply.applied_result)
        self.assertIn("REQUEST_EVIDENCE does not allow applied result", forbidden_apply.expected_error_contains)

        valid_proxy = by_id["ACCEPT_PROXY.valid"]
        self.assertTrue(valid_proxy.expected_valid)
        self.assertEqual(valid_proxy.applied_result["initial_result_id"], "IAR-0006")
        self.assertEqual(valid_proxy.applied_result["applied_policy"], "ACCEPT_PROXY")


if __name__ == "__main__":
    unittest.main()
