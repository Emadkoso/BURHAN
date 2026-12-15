"""Native engine-level decision replay tests under offline guards."""
from __future__ import annotations

import importlib.util

import pytest

from benchmarks.head_to_head.decision_replay import (
    run_sentience_replay, run_thespis_replay,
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
