"""Unit tests for exact native decision-trace replay comparison."""
import pytest

from benchmarks.head_to_head.decision_trace import (
    canonical_trace, compare_decision_traces, trace_fingerprint,
)

TRACE = [
    {"tick": 3, "sequence": 8, "actor_id": "npc-1", "action": "MOVE_E", "target": [2, 1],
     "reason": "follow evidence"},
    {"tick": 4, "sequence": 9, "actor_id": "npc-1", "action": "WAIT", "target": None,
     "confidence": 0.75},
]


def test_exact_trace_replay_passes():
    report = compare_decision_traces(TRACE, [dict(item) for item in TRACE])
    assert report["status"] == "pass"
    assert report["first_divergence"] is None
    assert report["control_sha256"] == report["restored_sha256"]


def test_behavioral_field_difference_fails_without_normalization():
    changed = [dict(item) for item in TRACE]
    changed[0]["target"] = [3, 1]
    report = compare_decision_traces(TRACE, changed)
    assert report["status"] == "fail"
    assert report["first_divergence"] == 0
    assert report["control_sha256"] != report["restored_sha256"]


def test_trace_length_difference_fails():
    report = compare_decision_traces(TRACE, TRACE[:1])
    assert report["status"] == "fail"
    assert report["first_divergence"] == 1


def test_timing_diagnostics_are_not_part_of_decision_record():
    with_timing = [dict(item, elapsed_ms=123.4) for item in TRACE]
    assert trace_fingerprint(TRACE) == trace_fingerprint(with_timing)


def test_duplicate_or_out_of_order_logical_positions_rejected():
    duplicate = [TRACE[0], dict(TRACE[0])]
    with pytest.raises(ValueError, match="duplicate"):
        canonical_trace(duplicate)
    reversed_trace = list(reversed(TRACE))
    with pytest.raises(ValueError, match="ordered"):
        canonical_trace(reversed_trace)


def test_missing_action_and_nonfinite_values_rejected():
    with pytest.raises(ValueError, match="action"):
        canonical_trace([{"tick": 1, "sequence": 1, "actor_id": "a", "target": None}])
    invalid = [dict(TRACE[0], confidence=float("nan"))]
    with pytest.raises(ValueError, match="Out of range"):
        canonical_trace(invalid)
