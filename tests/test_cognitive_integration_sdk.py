"""Contract tests for the unified host-facing integration SDK."""
import pytest

from burhan import (
    CognitiveIntegrationSDK, NPCBrain, UniversalAgentBrain,
    UniversalEmbodiedAdapter,
)
from burhan.kae_evidence_kernel import EpistemicState, Polarity


@pytest.fixture(params=["agent", "npc", "robot"])
def sdk(request):
    if request.param == "agent":
        runtime = UniversalAgentBrain(lambda messages: "ok")
    elif request.param == "npc":
        runtime = NPCBrain(ticks_per_game_day=86400)
    else:
        runtime = UniversalEmbodiedAdapter("integration-sdk-test")
    return CognitiveIntegrationSDK.attach(runtime)


def test_unified_observe_defaults_to_unknown_and_decisions_are_advisory(sdk):
    observed = sdk.observe("obs-1", {"sensor": "door", "value": "open"}, source_id="host-sensor", claim_id="door-open")
    assert observed["epistemic_state"] == "UNKNOWN"
    assessment = sdk.assess("decision-1", "door-open", {"intent": "inspect"})
    assert assessment["status"] == "blocked_unknown"
    assert assessment["execution_authorized"] is False
    assert sdk.verify("door-open")["state"] == "UNKNOWN"


def test_explicit_host_attestation_allows_advisory_assessment_but_never_execution(sdk):
    sdk.observe("obs-2", {"state": "clear"}, source_id="sensor", claim_id="area-clear")
    sdk.record_host_attestation(
        "attested-1", "area-clear", "host-verified-sensor",
        source_authenticated=True, content_verified=True,
    )
    assert sdk.verify("area-clear")["state"] == "SUPPORTED"
    assert sdk.remember_supported("area-clear", "area", "clear")["status"] == "stored"
    assert sdk.get_memory("area")["value"] == "clear"
    assessment = sdk.assess("decision-2", "area-clear", {"intent": "continue"})
    assert assessment["status"] == "advisory_ready"
    assert assessment["execution_authorized"] is False


def test_conflict_is_not_projected_to_shared_memory(sdk):
    sdk.record_host_attestation("support", "claim-x", "source-a",
                                source_authenticated=True, content_verified=True)
    sdk.record_host_attestation("refute", "claim-x", "source-b",
                                source_authenticated=True, content_verified=True,
                                polarity=Polarity.REFUTE)
    verification = sdk.verify("claim-x")
    assert verification["state"] == EpistemicState.CONFLICT.value
    assert verification["admissible"] is False
    assert len(verification["support_provenance"]) == 1
    assert len(verification["refutation_provenance"]) == 1
    assert any("source-a" in path for path in verification["support_provenance"])
    assert any("source-b" in path for path in verification["refutation_provenance"])
    assert any("source-a" in path for path in verification["provenance"])
    assert any("source-b" in path for path in verification["provenance"])
    assert sdk.remember_supported("claim-x", "unsafe", "value")["status"] == "withheld"
    assert sdk.get_memory("unsafe") is None


def test_attestation_flags_are_required_and_typed(sdk):
    with pytest.raises(TypeError, match="explicit booleans"):
        sdk.record_host_attestation("e", "c", "s", source_authenticated=1, content_verified=True)


def test_sdk_rejects_unrelated_runtime():
    with pytest.raises(TypeError, match="runtime must expose"):
        CognitiveIntegrationSDK(object())


def test_sdk_delegates_audit_to_runtime_cycle(sdk):
    assert sdk.audit()["cycle_ledger_valid"] is True
