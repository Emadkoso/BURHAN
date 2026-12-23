import pytest

from burhan import CognitiveEvidenceKernel, NPCBrain, UniversalAgentBrain, UniversalEmbodiedAdapter
from burhan.kae_evidence_kernel import EpistemicState, Polarity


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

    # Merely recording an observation is not enough to establish truth.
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
