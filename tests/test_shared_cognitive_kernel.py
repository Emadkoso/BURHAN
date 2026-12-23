import pytest

from burhan import (
    CognitiveCycleCoordinator, CognitiveEvidenceKernel, NPCBrain,
    UniversalAgentBrain, UniversalEmbodiedAdapter,
)
from burhan.kae_evidence_kernel import EpistemicState, Polarity
from burhan.tii import TIIEngine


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
    events = agent.memory.working_memory["cognitive_cycle_v1"]["events"]
    kinds = [event["event_type"] for event in events]
    assert kinds == ["observation_received", "decision", "feedback"]
    assert agent.evidence_kernel.audit_summary()["event_count"] == 0
    assert agent.cognitive_cycle.audit()["cycle_event_count"] == 3
