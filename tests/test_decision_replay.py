"""Native engine-level decision replay tests under offline guards."""
from __future__ import annotations

import importlib.util

import pytest

from benchmarks.head_to_head.decision_replay import (
    run_decision_replay_matrix, run_sentience_replay, run_thespis_replay,
)
from benchmarks.head_to_head.network_guard import (
    assert_model_calls_zero, assert_no_forbidden_model_modules,
    assert_no_network_calls, assert_no_subprocess_calls,
)


def _guarded(call):
    assert_no_forbidden_model_modules()
    with assert_no_network_calls(), assert_no_subprocess_calls():
        result = call()
    assert_no_forbidden_model_modules()
    return result


def test_sentience_native_decision_replay():
    result = _guarded(run_sentience_replay)
    assert result["comparison"]["status"] == "pass"
    assert result["comparison"]["control_count"] == 2
    assert result["control_trace"] == result["restored_trace"]


def test_thespis_native_decision_replay():
    if importlib.util.find_spec("thespis") is None:
        pytest.skip("optional Thespis SDK is not installed")
    result = _guarded(run_thespis_replay)
    assert result["comparison"]["status"] == "pass"
    assert result["comparison"]["control_count"] == 1
    assert result["control_trace"] == result["restored_trace"]



def test_fixed_seed_decision_replay_matrix():
    if importlib.util.find_spec("thespis") is None:
        pytest.skip("optional Thespis SDK is not installed")
    result = _guarded(lambda: run_decision_replay_matrix((7, 19, 41)))
    assert result["coverage_kind"] == "fixed_seed_replay_of_one_behavioral_fixture"
    assert result["seeds"] == [7, 19, 41]
    assert result["case_count"] == 3
    assert result["engine_summary"]["sentience"]["passed"] == 3
    assert result["engine_summary"]["thespis"]["passed"] == 3
    for case in result["cases"]:
        assert all(item["comparison"]["status"] == "pass" for item in case["engines"])


def test_fixed_seed_matrix_rejects_duplicate_or_invalid_seeds():
    with pytest.raises(ValueError, match="unique"):
        run_decision_replay_matrix((7, 7))
    with pytest.raises(ValueError, match="non-negative"):
        run_decision_replay_matrix((True,))
