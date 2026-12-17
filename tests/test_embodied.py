import pytest

from sentience.embodied import UniversalEmbodiedAdapter


def test_observe_decide_feedback_lifecycle():
    adapter = UniversalEmbodiedAdapter("ground_robot_sim")
    observation = adapter.observe(1, {"pose": [0, 0], "obstacles": []})
    decision = adapter.decide({"goal": "inspect_waypoint", "waypoint_id": "wp-1"})
    assert observation.sequence == 1
    assert decision.observation_sequence == 1
    assert adapter.feedback(decision.decision_id, "accepted").status == "accepted"
    assert adapter.feedback(decision.decision_id, "completed").status == "completed"


def test_requires_observation_and_one_decision_per_observation():
    adapter = UniversalEmbodiedAdapter("sim")
    with pytest.raises(RuntimeError):
        adapter.decide({"intent": "wait"})
    adapter.observe(0, {"state": "ready"})
    adapter.decide({"intent": "wait"})
    with pytest.raises(RuntimeError):
        adapter.decide({"intent": "wait"})


def test_observation_sequence_must_increase():
    adapter = UniversalEmbodiedAdapter("sim")
    adapter.observe(3, {"x": 1})
    with pytest.raises(ValueError):
        adapter.observe(3, {"x": 2})
    with pytest.raises(ValueError):
        adapter.observe(2, {"x": 2})


def test_feedback_rejects_unknown_duplicate_and_terminal_replay():
    adapter = UniversalEmbodiedAdapter("sim")
    adapter.observe(1, {"state": "ready"})
    decision = adapter.decide({"intent": "wait"})
    with pytest.raises(ValueError):
        adapter.feedback("not-the-id", "completed")
    adapter.feedback(decision.decision_id, "accepted")
    with pytest.raises(ValueError):
        adapter.feedback(decision.decision_id, "accepted")
    adapter.feedback(decision.decision_id, "failed")
    with pytest.raises(ValueError):
        adapter.feedback(decision.decision_id, "completed")


def test_payloads_are_bounded_json_and_finite():
    adapter = UniversalEmbodiedAdapter("sim", max_payload_bytes=256)
    with pytest.raises(ValueError):
        adapter.observe(1, {"bad": float("nan")})
    with pytest.raises(ValueError):
        adapter.observe(1, {"blob": "x" * 300})


def test_new_observation_allows_new_decision_and_old_feedback_is_stale():
    adapter = UniversalEmbodiedAdapter("sim")
    adapter.observe(1, {"state": "a"})
    first = adapter.decide({"intent": "wait"})
    adapter.observe(2, {"state": "b"})
    second = adapter.decide({"intent": "wait"})
    assert first.decision_id != second.decision_id
    with pytest.raises(ValueError):
        adapter.feedback(first.decision_id, "completed")
