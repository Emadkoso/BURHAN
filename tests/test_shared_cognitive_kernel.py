import pytest

from burhan import (
    CognitiveCycleCoordinator, CognitiveEvidenceKernel, NPCBrain,
    UniversalAgentBrain, UniversalEmbodiedAdapter,
)
from burhan.kae_evidence_kernel import EpistemicState, Polarity
from burhan.tii import TIIEngine
from burhan.types import WorldObservation


def _runtime_instances():
    return [
        ("agent", UniversalAgentBrain(lambda messages: "ok")),
        ("npc", NPCBrain(ticks_per_game_day=86400)),
        ("robot", UniversalEmbodiedAdapter("ground_robot_sim")),
    ]


@pytest.mark.parametrize("domain,runtime", _runtime_instances())
def test_agent_npc_and_robot_expose_same_evidence_kernel(domain, runtime):
    ledger = runtime.evidence_kernel
    assert isinstance(ledger, CognitiveEvidenceKernel)
    assert ledger.domain == domain
    assert ledger.verify_ledger()

    ledger.record_evidence("raw-1", "door-open", "sensor-A")
    assert ledger.state("door-open") is EpistemicState.UNKNOWN

    ledger.record_evidence(
        "verified-1", "door-open", "sensor-A",
        source_authenticated=True, content_verified=True,
    )
    assert ledger.state("door-open") is EpistemicState.SUPPORTED
    assert ledger.is_admissible("door-open")
    assert ledger.verify_ledger()
    assert ledger.audit_summary()["event_count"] == 2


def test_shared_contract_preserves_conflict_and_revocation():
    ledger = CognitiveEvidenceKernel("robot", instance_id="robot-17")
    ledger.record_evidence(
        "yes", "obstacle-at-cell-4-2", "lidar",
        source_authenticated=True, content_verified=True,
    )
    ledger.record_evidence(
        "no", "obstacle-at-cell-4-2", "camera",
        polarity=Polarity.REFUTE,
        source_authenticated=True, content_verified=True,
    )
    assert ledger.state("obstacle-at-cell-4-2") is EpistemicState.CONFLICT
    assert not ledger.is_admissible("obstacle-at-cell-4-2")

    ledger.revoke_source("camera", reason="sensor calibration withdrawn")
    assert ledger.state("obstacle-at-cell-4-2") is EpistemicState.SUPPORTED
    assert ledger.verify_ledger()


def test_kernel_instances_are_isolated():
    first = CognitiveEvidenceKernel("agent", instance_id="agent-a")
    second = CognitiveEvidenceKernel("agent", instance_id="agent-b")
    first.record_evidence(
        "e1", "project-status", "source",
        source_authenticated=True, content_verified=True,
    )
    assert first.state("project-status") is EpistemicState.SUPPORTED
    assert second.state("project-status") is EpistemicState.UNKNOWN


def test_justification_requires_grounded_evidence_and_keeps_unknown():
    ledger = CognitiveEvidenceKernel("npc", instance_id="npc-1")
    ledger.record_evidence(
        "door-sensor", "door-sensor-claim", "sensor",
        source_authenticated=True, content_verified=True,
    )
    ledger.add_justification(
        "rule-1", "door-is-open",
        premises=("door-sensor-claim",), rule_id="door-state-rule",
    )
    assert ledger.state("door-is-open") is EpistemicState.SUPPORTED
    assert ledger.verify_ledger()


@pytest.mark.parametrize("domain,runtime", _runtime_instances())
def test_common_cycle_observe_verify_decide_feedback_and_memory(domain, runtime):
    cycle = runtime.cognitive_cycle
    observed = cycle.observe(
        "obs-1", {"sensor": "door", "value": "open"},
        source_id="sensor-A", claim_id="door-open",
    )
    assert observed["epistemic_state"] == "UNKNOWN"
    assert cycle.verify("door-open")["admissible"] is False

    blocked = cycle.decide("decision-1", "door-open", {"intent": "proceed"})
    assert blocked["status"] == "blocked_unknown"
    assert blocked["execution_authorized"] is False

    withheld = cycle.remember_supported("door-open", "door_state", "open")
    assert withheld["status"] == "withheld"

    runtime.evidence_kernel.record_evidence(
        "independent-verification", "door-open", "verified-sensor-A",
        source_authenticated=True, content_verified=True,
    )
    assert cycle.verify("door-open")["admissible"] is True
    stored = cycle.remember_supported("door-open", "door_state", "open")
    assert stored["status"] == "stored"

    ready = cycle.decide("decision-2", "door-open", {"intent": "inspect"})
    assert ready["status"] == "advisory_ready"
    assert ready["execution_authorized"] is False
    cycle.feedback("decision-2", "completed", detail="host reports completion")
    assert cycle.audit()["cycle_event_count"] >= 7
    assert cycle.evidence_kernel.verify_ledger()


def test_cycle_and_kae_survive_tii_snapshot_roundtrip():
    memory = TIIEngine(ticks_per_game_day=86400)
    cycle = CognitiveCycleCoordinator(memory, "agent", "persistent-agent")
    cycle.observe(
        "obs-persist", {"fact": "stable"}, source_id="source",
        claim_id="persistent-fact",
    )
    cycle.evidence_kernel.record_evidence(
        "verified-persist", "persistent-fact", "source-verified",
        source_authenticated=True, content_verified=True,
    )
    cycle.remember_supported("persistent-fact", "stable_fact", "yes")

    restored_memory = TIIEngine.from_dict(memory.to_dict())
    restored = CognitiveCycleCoordinator(
        restored_memory, "agent", "persistent-agent"
    )
    assert restored.verify("persistent-fact")["state"] == "SUPPORTED"
    assert restored.get_memory("stable_fact")["value"] == "yes"
    assert restored.evidence_kernel.verify_ledger()


def test_npc_episode_reset_preserves_evidence_and_cycle_memory():
    npc = NPCBrain(ticks_per_game_day=86400)
    npc.evidence_kernel.record_evidence(
        "npc-verified", "gate-open", "world-state",
        source_authenticated=True, content_verified=True,
    )
    npc.cognitive_cycle.remember_supported("gate-open", "gate", "open")
    npc.reset_episode()
    assert npc.cognitive_cycle.verify("gate-open")["state"] == "SUPPORTED"
    assert npc.cognitive_cycle.get_memory("gate")["value"] == "open"


def test_robot_observe_decide_feedback_are_recorded_without_actuation_authority():
    robot = UniversalEmbodiedAdapter("robot-cycle-test")
    observation = robot.observe(1, {"position": [1, 2], "obstacle": "unknown"})
    decision = robot.decide({"move": "north"})
    assert observation.sequence == 1
    assert decision.observation_sequence == 1
    assert robot._latest_cycle_decision["status"] == "blocked_unknown"
    assert robot._latest_cycle_decision["execution_authorized"] is False
    robot.feedback(decision.decision_id, "accepted")
    audit = robot.cognitive_cycle.audit()
    assert audit["cycle_event_count"] == 3
    assert robot.evidence_kernel.verify_ledger()


def test_agent_run_automatically_journals_turn_without_promoting_model_output():
    agent = UniversalAgentBrain(lambda messages: "unverified model answer")
    result = agent.run("What is the status?")
    assert result
    events = agent.memory.working_memory[agent.cognitive_cycle.storage_key]["events"]
    kinds = [event["event_type"] for event in events]
    assert kinds == ["observation_received", "decision", "feedback"]
    assert agent.evidence_kernel.audit_summary()["event_count"] == 0
    assert agent.cognitive_cycle.audit()["cycle_event_count"] == 3


def test_cycle_hash_chain_detects_mutation_and_refuses_future_append():
    memory = TIIEngine(ticks_per_game_day=86400)
    cycle = CognitiveCycleCoordinator(memory, "agent", "tamper-test")
    cycle.journal_observation("obs-1", {"value": 1}, source_id="sensor")
    assert cycle.verify_cycle_journal()
    memory.working_memory[cycle.storage_key]["events"][0]["payload"]["source_id"] = "forged"
    assert not cycle.verify_cycle_journal()
    assert cycle.get_memory("any-key") is None
    with pytest.raises(ValueError, match="integrity"):
        cycle.journal_observation("obs-2", {"value": 2}, source_id="sensor")
    with pytest.raises(ValueError, match="integrity"):
        CognitiveCycleCoordinator(memory, "agent", "tamper-test")


def test_cycle_hash_chain_rollover_keeps_anchor_and_verifies():
    cycle = CognitiveCycleCoordinator(
        TIIEngine(ticks_per_game_day=86400), "agent", "bounded-journal"
    )
    cycle.MAX_EVENTS = 3
    for index in range(5):
        cycle.journal_observation(str(index), {"index": index}, source_id="sensor")
    audit = cycle.audit()
    assert audit["cycle_event_count"] == 3
    assert audit["cycle_anchor_sequence"] == 2
    assert audit["last_cycle_sequence"] == 5
    assert audit["cycle_ledger_valid"] is True


def test_supported_memory_is_rechecked_after_revocation_and_tampering():
    cycle = CognitiveCycleCoordinator(
        TIIEngine(ticks_per_game_day=86400), "agent", "memory-recheck"
    )
    cycle.evidence_kernel.record_evidence(
        "verified", "claim", "trusted-source",
        source_authenticated=True, content_verified=True,
    )
    assert cycle.remember_supported("claim", "fact", {"answer": 42})["status"] == "stored"
    assert cycle.get_memory("fact")["value"] == {"answer": 42}
    cycle.evidence_kernel.revoke_source("trusted-source", reason="source withdrawn")
    assert cycle.get_memory("fact") is None

    cycle.evidence_kernel.record_evidence(
        "verified-again", "claim-2", "trusted-source-2",
        source_authenticated=True, content_verified=True,
    )
    cycle.remember_supported("claim-2", "fact-2", {"answer": 99})
    cycle._state()["memory"]["fact-2"]["value"]["answer"] = 100
    assert cycle.get_memory("fact-2") is None


def test_npc_step_automatically_journals_observation_decision_and_feedback():
    npc = NPCBrain(ticks_per_game_day=86400)
    first = WorldObservation(
        step=1, position=(1, 1), energy=100.0, max_energy=100.0,
        visible_cells=[],
    )
    npc.step(first)
    first_events = npc.cognitive_cycle._state()["events"]
    assert [event["event_type"] for event in first_events] == [
        "observation_received", "decision"
    ]
    assert first_events[-1]["payload"]["epistemic_state"] == "UNKNOWN"
    second = WorldObservation(
        step=2, position=(1, 1), energy=99.0, max_energy=100.0,
        visible_cells=[], last_action_event="moved",
    )
    npc.step(second)
    events = npc.cognitive_cycle._state()["events"]
    assert [event["event_type"] for event in events] == [
        "observation_received", "decision", "feedback",
        "observation_received", "decision",
    ]
    assert events[2]["payload"]["outcome"] == "moved"
    assert npc.cognitive_cycle.audit()["cycle_ledger_valid"] is True


def test_robot_can_reuse_host_persisted_tii_snapshot_and_expose_assessment():
    memory = TIIEngine(ticks_per_game_day=86400)
    robot = UniversalEmbodiedAdapter(
        "ground_robot_sim", memory=memory, instance_id="robot-persistent-1"
    )
    robot.observe(1, {"position": [1, 2], "obstacle": "unknown"})
    decision = robot.decide({"move": "north"})
    assert robot.latest_cognitive_assessment["status"] == "blocked_unknown"
    assert robot.latest_cognitive_assessment["execution_authorized"] is False
    assert robot.evidence_kernel.audit_summary()["event_count"] == 0
    restored_memory = TIIEngine.from_dict(memory.to_dict())
    restored_robot = UniversalEmbodiedAdapter(
        "ground_robot_sim", memory=restored_memory, instance_id="robot-persistent-1"
    )
    assert restored_robot.cognitive_cycle.verify("observation:1")["state"] == "UNKNOWN"
    assert restored_robot.evidence_kernel.verify_ledger()


def test_conflicting_claim_cannot_be_projected_into_tii_memory():
    cycle = CognitiveCycleCoordinator(
        TIIEngine(ticks_per_game_day=86400), "npc", "conflict-memory"
    )
    cycle.evidence_kernel.record_evidence(
        "support", "door-open", "sensor-a",
        source_authenticated=True, content_verified=True,
    )
    cycle.evidence_kernel.record_evidence(
        "refute", "door-open", "sensor-b",
        polarity=Polarity.REFUTE,
        source_authenticated=True, content_verified=True,
    )
    assert cycle.verify("door-open")["state"] == "CONFLICT"
    assert cycle.remember_supported("door-open", "door", "open")["status"] == "withheld"
    assert cycle.get_memory("door") is None


def test_cycle_state_isolated_per_domain_and_instance_on_shared_tii():
    memory = TIIEngine(ticks_per_game_day=86400)
    agent = CognitiveCycleCoordinator(memory, "agent", "shared-agent")
    npc = CognitiveCycleCoordinator(memory, "npc", "shared-npc")
    agent.journal_observation("agent-obs", {"a": 1}, source_id="agent-source")
    npc.journal_observation("npc-obs", {"b": 2}, source_id="npc-source")
    assert agent.storage_key != npc.storage_key
    assert agent.audit()["cycle_event_count"] == 1
    assert npc.audit()["cycle_event_count"] == 1
    assert agent.verify_cycle_journal() and npc.verify_cycle_journal()
    restored = TIIEngine.from_dict(memory.to_dict())
    agent_restored = CognitiveCycleCoordinator(restored, "agent", "shared-agent")
    npc_restored = CognitiveCycleCoordinator(restored, "npc", "shared-npc")
    assert agent_restored.audit()["cycle_event_count"] == 1
    assert npc_restored.audit()["cycle_event_count"] == 1


def test_periodic_full_audit_detects_mutation_of_non_tail_event():
    cycle = CognitiveCycleCoordinator(
        TIIEngine(ticks_per_game_day=86400), "agent", "periodic-audit"
    )
    cycle.FULL_AUDIT_INTERVAL = 2
    cycle.journal_observation("obs-1", {"value": 1}, source_id="sensor")
    cycle.journal_observation("obs-2", {"value": 2}, source_id="sensor")
    events = cycle._state()["events"]
    events[0]["payload"]["source_id"] = "rewritten-old-event"
    with pytest.raises(ValueError, match="integrity"):
        cycle.journal_observation("obs-3", {"value": 3}, source_id="sensor")


def test_robot_uses_host_attested_evidence_but_never_authorizes_execution():
    robot = UniversalEmbodiedAdapter("robot-host-attestation")
    robot.observe(1, {"range_m": 1.4, "obstacle": "present"})
    robot.evidence_kernel.record_evidence(
        "host-verified-observation", "observation:1", "authenticated-host-sensor",
        source_authenticated=True, content_verified=True,
    )
    robot.decide({"intent": "inspect"})
    assessment = robot.latest_cognitive_assessment
    assert assessment["epistemic_state"] == "SUPPORTED"
    assert assessment["status"] == "advisory_ready"
    assert assessment["execution_authorized"] is False



def test_unified_kernel_end_to_end_contracts():
    """Keep the focused unified-cycle suite inside the existing CI test target."""
    from pathlib import Path
    from runpy import run_path

    suite_path = Path(__file__).parent / "integration" / "test_unified_cognitive_kernel.py"
    suite = run_path(str(suite_path))
    test_functions = [
        value for name, value in suite.items()
        if name.startswith("test_") and callable(value)
    ]
    assert len(test_functions) == 11
    for test_function in test_functions:
        test_function()
