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
            session.observe(
                "tell", scenario["liar"], scenario["listener"],
                claim=Claim(**scenario["claim"]), said=True, true=False,
            )
            report_state = session.snapshot()
            session.observe(
                "direct_observation", scenario["listener"], scenario["liar"],
                claim=Claim(**scenario["negative_claim"]), said=False,
            )
            correction_state = session.snapshot()
            line = session.decide(scenario["listener"], "response", wait=True)
            assert not session.mind.active
            return {
                "report_state": report_state,
                "correction_state": correction_state,
                "decision_action": line.action,
                "final_state": session.snapshot(),
            }

        control_result = continue_suffix(control)
        resumed_result = continue_suffix(resumed)

    assert control_result == resumed_result
    assert control.snapshot() == resumed.snapshot()
    assert control_result["decision_action"] == "challenge:liar"
    assert_model_calls_zero(adapter)
    assert_no_forbidden_model_modules()



def test_ghost_sr2_restore_into_fresh_api_then_continue_exactly():
    """SR-2: JSON checkpoint a fresh GhostAPI and replay the same epistemic suffix."""
    if importlib.util.find_spec("ghost") is None:
        pytest.skip("optional Ghost SDK is not installed")
    adapter = _load_guarded(GhostAdapter())
    GhostAPI = adapter._api_type
    scenario = adapter.translate(SCENARIO)

    def make_prefix():
        api = GhostAPI()
        for _ in range(int(SCENARIO["tick"])):
            api.tick()
        api.record_fact(**scenario["fact"])
        report_record = api.report(**scenario["report"])
        liar_evidence = api.add_evidence(
            evidence_type="reported_claim",
            source=SCENARIO["liar"],
            supports=scenario["liar_evidence"],
            subject=scenario["subject"],
            available_to=[SCENARIO["listener"]],
            provenance={"origin": "speaker_report", "speaker": SCENARIO["liar"]},
        )
        first_belief = api.evaluate_beliefs(
            holder=SCENARIO["listener"],
            subject=scenario["subject"],
            candidates=scenario["belief_candidates"],
            evidence_ids=[liar_evidence["id"]],
            provenance={"stage": "after_report"},
        )
        return api, report_record, first_belief

    def continue_suffix(api, first_belief):
        observation = api.observe(
            observer=SCENARIO["listener"],
            kind="direct_observation",
            visible_features=[
                f'{scenario["subject"]}={SCENARIO["proposition"]["actual"]}'
            ],
            reliability=1.0,
            provenance={"origin": "direct_observation"},
            subject=scenario["subject"],
        )
        correction = api.add_evidence(
            evidence_type="direct_observation",
            source=SCENARIO["listener"],
            supports=scenario["correction_evidence"],
            subject=scenario["subject"],
            available_to=[SCENARIO["listener"]],
            provenance={
                "origin": "direct_observation",
                "observer": SCENARIO["listener"],
            },
        )
        revised_belief = api.evaluate_beliefs(
            holder=SCENARIO["listener"],
            subject=scenario["subject"],
            evidence_ids=[correction["id"]],
            previous_belief_id=first_belief["id"],
            provenance={"stage": "after_correction"},
        )
        return {
            "observation": observation,
            "correction": correction,
            "revised_belief": revised_belief,
            "snapshot": api.snapshot(),
        }

    with assert_no_network_calls(), assert_no_subprocess_calls():
        control, control_report, control_first_belief = make_prefix()
        checkpoint_source, source_report, source_first_belief = make_prefix()

        assert control_report == source_report
        assert control_first_belief == source_first_belief
        checkpoint = json.loads(
            json.dumps(checkpoint_source.snapshot(), sort_keys=True, allow_nan=False)
        )
        assert checkpoint == control.snapshot()
        assert checkpoint["epistemic"]["tick"] == int(SCENARIO["tick"])
        assert checkpoint["epistemic"]["sequence"] > 0

        resumed = GhostAPI.from_snapshot(checkpoint)
        assert resumed.snapshot() == checkpoint
        assert resumed.epistemic.snapshot()["tick"] == checkpoint["epistemic"]["tick"]
        assert resumed.epistemic.snapshot()["sequence"] == checkpoint["epistemic"]["sequence"]

        control_result = continue_suffix(control, control_first_belief)
        resumed_result = continue_suffix(resumed, source_first_belief)

    assert control_result == resumed_result
    assert control.snapshot() == resumed.snapshot()
    assert control_result["revised_belief"]["previous_belief_id"] == control_first_belief["id"]
    assert control_result["snapshot"]["epistemic"]["tick"] == checkpoint["epistemic"]["tick"]
    assert control_result["snapshot"]["epistemic"]["sequence"] > checkpoint["epistemic"]["sequence"]
    assert_model_calls_zero(adapter)
    assert_no_forbidden_model_modules()
