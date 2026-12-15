"""Independent native behavioral scenario suite tests."""
from __future__ import annotations

import json

from benchmarks.head_to_head.behavioral_scenarios import (
    SCENARIO_IDS,
    run_behavioral_scenario_suite,
)


def test_all_preregistered_behavioral_scenarios_meet_expected_outcomes():
    report = run_behavioral_scenario_suite()
    assert report["suite_id"] == "sentience-core-behavioral-v1"
    assert report["coverage_kind"] == "native_component_behavior_fixtures"
    assert report["case_count"] == 4
    assert report["passed"] == 4
    assert report["failed"] == []
    assert [case["scenario_id"] for case in report["cases"]] == list(SCENARIO_IDS)
    assert all(case["pass"] for case in report["cases"])


def test_behavioral_scenario_suite_is_reproducible():
    first = run_behavioral_scenario_suite()
    second = run_behavioral_scenario_suite()
    assert json.dumps(first, sort_keys=True, allow_nan=False) == json.dumps(
        second, sort_keys=True, allow_nan=False
    )


def test_cross_engine_status_is_not_falsely_claimed():
    report = run_behavioral_scenario_suite()
    assert report["cross_engine_status"] == "not_comparable"
