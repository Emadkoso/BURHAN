#!/usr/bin/env python3
"""Positive and negative acceptance controls for product_gate.validate."""
from __future__ import annotations

import unittest

from product_gate import SELECTIONS, validate


def valid_environment() -> dict[str, str]:
    env = {
        "EVENT_NAME": "push",
        "CHANGES_RESULT": "success",
        "ROUTER_RESULT": "success",
        "CHANGELOG_REQUIRED": "false",
    }
    env.update({name: "false" for name in SELECTIONS})
    return env


class ProductGateTests(unittest.TestCase):
    def test_all_unselected_suites_pass_after_router_success(self) -> None:
        self.assertEqual(validate(valid_environment()), [])

    def test_missing_selection_is_rejected(self) -> None:
        env = valid_environment()
        del env["EBI_SELECTED"]
        self.assertTrue(any("EBI_SELECTED" in item for item in validate(env)))

    def test_malformed_selection_is_rejected(self) -> None:
        env = valid_environment()
        env["POLICY_SELECTED"] = ""
        self.assertTrue(any("POLICY_SELECTED" in item for item in validate(env)))

    def test_selected_suite_failure_is_rejected(self) -> None:
        env = valid_environment()
        env.update(POLICY_SELECTED="true", POLICY_RESULT="failure")
        self.assertTrue(any("POLICY_RESULT" in item for item in validate(env)))

    def test_selected_suite_skipped_is_rejected(self) -> None:
        env = valid_environment()
        env.update(EBI_SELECTED="true", EBI_RESULT="skipped")
        self.assertTrue(any("EBI_RESULT" in item for item in validate(env)))

    def test_selected_suite_missing_result_is_rejected(self) -> None:
        env = valid_environment()
        env["WARRANT_SELECTED"] = "true"
        self.assertTrue(any("WARRANT_RESULT" in item for item in validate(env)))

    def test_change_detection_failure_is_rejected(self) -> None:
        env = valid_environment()
        env["CHANGES_RESULT"] = "failure"
        self.assertTrue(any("Change detection" in item for item in validate(env)))

    def test_router_failure_is_rejected(self) -> None:
        env = valid_environment()
        env["ROUTER_RESULT"] = "skipped"
        self.assertTrue(any("Routing self-test" in item for item in validate(env)))

    def test_product_pull_request_requires_changelog(self) -> None:
        env = valid_environment()
        env.update(EVENT_NAME="pull_request", CHANGELOG_REQUIRED="true",
                   CHANGELOG_RESULT="skipped")
        self.assertTrue(any("Changelog contract" in item for item in validate(env)))

    def test_product_pull_request_with_changelog_passes(self) -> None:
        env = valid_environment()
        env.update(EVENT_NAME="pull_request", CHANGELOG_REQUIRED="true",
                   CHANGELOG_RESULT="success")
        self.assertEqual(validate(env), [])

    def test_documentation_only_pull_request_may_skip_changelog(self) -> None:
        env = valid_environment()
        env.update(EVENT_NAME="pull_request", CHANGELOG_REQUIRED="false",
                   CHANGELOG_RESULT="skipped")
        self.assertEqual(validate(env), [])

    def test_ci_infrastructure_pull_request_may_skip_changelog(self) -> None:
        env = valid_environment()
        env.update(EVENT_NAME="pull_request", CHANGELOG_REQUIRED="false",
                   CHANGELOG_RESULT="skipped")
        self.assertEqual(validate(env), [])

    def test_missing_changelog_requirement_is_rejected(self) -> None:
        env = valid_environment()
        del env["CHANGELOG_REQUIRED"]
        self.assertTrue(any("CHANGELOG_REQUIRED" in item for item in validate(env)))

    def test_native_selection_requires_both_native_and_python_results(self) -> None:
        env = valid_environment()
        env.update(NATIVE_SELECTED="true", NPC_NATIVE_RESULT="success",
                   NPC_PYTHON_RESULT="failure")
        errors = validate(env)
        self.assertTrue(any("NPC_PYTHON_RESULT" in item for item in errors))


if __name__ == "__main__":
    unittest.main(verbosity=2)
