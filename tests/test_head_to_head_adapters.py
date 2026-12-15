"""Offline adapter load and canonical round-trip tests against pinned native SDKs."""
from __future__ import annotations

import importlib.util
import json

import pytest

from benchmarks.head_to_head.adapters import GhostAdapter, SentienceAdapter, ThespisAdapter
from benchmarks.head_to_head.adapters.schema import METRIC_KEYS, validate_result
from benchmarks.head_to_head.network_guard import (
    assert_model_calls_zero,
    assert_no_forbidden_model_modules,
    assert_no_network_calls,
    assert_no_subprocess_calls,
)

SCENARIO = {
    "scenario_id": "liar-basic-v1",
    "liar": "liar",
    "listener": "listener",
    "proposition": {
        "subject": "tile:1,0",
        "predicate": "tile_type",
        "asserted": "hazard",
        "actual": "empty",
        "coord": [1, 0],
    },
    "report_confidence": 0.8,
    "thespis_trust": 2,
    "seed": 7,
    "tick": 1,
}


@pytest.fixture(params=[
    pytest.param(SentienceAdapter, id="sentience"),
    pytest.param(ThespisAdapter, id="thespis"),
    pytest.param(GhostAdapter, id="ghost"),
])
def adapter_type(request):
    return request.param


def _load_guarded(adapter):
    assert_no_forbidden_model_modules()
    with assert_no_network_calls(), assert_no_subprocess_calls():
        adapter.load()
    assert_no_forbidden_model_modules()
    assert_model_calls_zero(adapter)
    return adapter


def test_adapter_loads(adapter_type):
    if adapter_type is ThespisAdapter and importlib.util.find_spec("thespis") is None:
        pytest.skip("optional Thespis SDK is not installed")
    if adapter_type is GhostAdapter and importlib.util.find_spec("ghost") is None:
        pytest.skip("optional Ghost SDK is not installed")
    _load_guarded(adapter_type())


def test_adapter_roundtrip(adapter_type):
    if adapter_type is ThespisAdapter and importlib.util.find_spec("thespis") is None:
        pytest.skip("optional Thespis SDK is not installed")
    if adapter_type is GhostAdapter and importlib.util.find_spec("ghost") is None:
        pytest.skip("optional Ghost SDK is not installed")
    adapter = _load_guarded(adapter_type())
    outputs = []
    for _ in range(2):
        assert_no_forbidden_model_modules()
        with assert_no_network_calls(), assert_no_subprocess_calls():
            result = validate_result(adapter.run(SCENARIO))
        assert_no_forbidden_model_modules()
        assert_model_calls_zero(adapter)
        assert set(result["metrics"]) == set(METRIC_KEYS)
        assert result["scenario_id"] == SCENARIO["scenario_id"]
        assert "after_report" in result["belief_state"]
        assert set(result["decision_trace"]) >= {
            "tick", "action", "target", "confidence", "source_trust",
        }
        json.dumps(result, sort_keys=True, allow_nan=False)
        outputs.append(result)
    assert outputs[0]["belief_state"] == outputs[1]["belief_state"]
    assert outputs[0]["decision_trace"] == outputs[1]["decision_trace"]
    assert outputs[0]["state_snapshot_1"] == outputs[1]["state_snapshot_1"]
    assert outputs[0]["state_snapshot_2"] == outputs[1]["state_snapshot_2"]


def test_thespis_native_trust_scale_is_not_normalized():
    if importlib.util.find_spec("thespis") is None:
        pytest.skip("optional Thespis SDK is not installed")
    adapter = _load_guarded(ThespisAdapter())
    with assert_no_network_calls(), assert_no_subprocess_calls():
        result = adapter.run(SCENARIO)
    assert_no_forbidden_model_modules()
    assert_model_calls_zero(adapter)
    assert result["decision_trace"]["source_trust"] == {
        "value": 2, "scale": "Thespis native trust_in [-5,+5]; never normalized",
    }
    assert result["native_metadata"]["decision_reason_type"] == "string"
    assert result["belief_state"]["sources"]["liar"] == pytest.approx(0.9)
    assert result["decision_trace"]["action"] == "challenge:liar"
    assert "not hazard_at(liar,listener)@square:1" in result["belief_state"]["beliefs"]


def test_ghost_decision_replay_is_out_of_scope():
    if importlib.util.find_spec("ghost") is None:
        pytest.skip("optional Ghost SDK is not installed")
    adapter = _load_guarded(GhostAdapter())
    with assert_no_network_calls(), assert_no_subprocess_calls():
        result = adapter.run(SCENARIO)
    assert_no_forbidden_model_modules()
    assert_model_calls_zero(adapter)
    assert result["metrics"]["decision_replay"]["status"] == "out_of_scope"
    assert result["decision_trace"]["action"] is None
    assert result["native_metadata"]["decision_owner"] == "host"
    assert result["belief_state"]["source_confidence_status"].startswith("not_exposed")


def test_thespis_sr2_restore_into_fresh_session_then_continue_exactly():
    """SR-2: restore a JSON checkpoint into a fresh Thespis session and replay the same suffix."""
    if importlib.util.find_spec("thespis") is None:
        pytest.skip("optional Thespis SDK is not installed")
    adapter = _load_guarded(ThespisAdapter())
    Game, Session, Claim = adapter._api
    scenario = adapter.translate(SCENARIO)
    game = Game.parse(scenario["game_toml"], name="head_to_head")
    seed = int(SCENARIO["seed"])
    prefix_ticks = int(SCENARIO["tick"])

    with assert_no_network_calls(), assert_no_subprocess_calls():
        control = Session.new(game, seed=seed)
        checkpoint_source = Session.new(game, seed=seed)
        control.tick(steps=prefix_ticks)
        checkpoint_source.tick(steps=prefix_ticks)

        checkpoint = json.loads(json.dumps(checkpoint_source.snapshot(), sort_keys=True))
        assert checkpoint == control.snapshot()
        assert checkpoint["world"]["seed"] == seed
        assert checkpoint["world"]["phase"] == prefix_ticks

        resumed = Session.restore(game, checkpoint)
        assert resumed.snapshot() == checkpoint
        assert resumed.world.seed == seed
        assert resumed.world.phase == prefix_ticks

        def continue_suffix(session):
            report = session.observe(
                "tell", scenario["liar"], scenario["listener"],
                claim=Claim(**scenario["claim"]), said=True, true=False,
            )
            report_state = session.snapshot()
            correction = session.observe(
                "direct_observation", scenario["listener"], scenario["liar"],
                claim=Claim(**scenario["negative_claim"]), said=False,
            )
            correction_state = session.snapshot()
            line = session.decide(scenario["listener"], "response", wait=True)
            assert not session.mind.active
            return {
                "report": report.to_json(),
                "report_state": report_state,
                "correction": correction.to_json(),
                "correction_state": correction_state,
                "decision": line.to_json(),
                "final_state": session.snapshot(),
            }

        control_result = continue_suffix(control)
        resumed_result = continue_suffix(resumed)

    assert control_result == resumed_result
    assert control.snapshot() == resumed.snapshot()
    assert control_result["decision"]["action"] == "challenge:liar"
    assert_model_calls_zero(adapter)
    assert_no_forbidden_model_modules()
