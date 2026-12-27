"""End-to-end integration tests for the composed BURHAN cognitive kernel.

These tests are offline and deterministic. They exercise the real TII/KAE,
AL-MIZAN, Truth Verifier, Warrant, EBI, GATE and UDT implementations.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Optional

import pytest

from burhan import UnifiedCognitiveKernel
from burhan.al_mizan import EvidenceItem
from burhan.semantic_understanding import UniversalSemanticUnderstanding
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from examples.python.evidence_decision_cycle import (
    _CLAIM,
    _DEMO_ISSUER_ID,
    _DEMO_ONLY_KEY,
    _EVIDENCE_SPAN,
    _ebi_transition,
    _signed_warrant_request,
)
from gate_v01.policy import GatePolicy
from gate_v01.warrant_adapter import WARRANT_ENGINE_NAME, replay_warrant_event
from udt_v01.adapters.ebi_adapter import EBI_ADAPTER_ENGINE_NAME, replay_ebi_event
from udt_v01.replay import replay_trace


def _kernel() -> UnifiedCognitiveKernel:
    return UnifiedCognitiveKernel(
        instance_id="e2e-integration-test",
        semantic_checker=lambda claim, quote: "SUPPORTS",
        gate_policy=GatePolicy(mode="enforce", block_on_undetermined=True),
        evidence_verifier=HMACEvidenceRegistryVerifier(
            {_DEMO_ISSUER_ID: _DEMO_ONLY_KEY}
        ),
        semantic_understanding=UniversalSemanticUnderstanding(
            parser=lambda text, **kwargs: {
                "text": text,
                "language_tag": "en",
                "scripts": ["Latin"],
                "intent": {"label": "test-observation", "confidence": 1.0},
                "status": "parsed",
            }
        ),
    )


def _evidence(*, second_stance: Optional[str] = None) -> list[EvidenceItem]:
    items = [
        EvidenceItem(
            evidence_id="DEMO-EVIDENCE-001",
            source="independently_checked_demo_host",
            quote=_EVIDENCE_SPAN,
            confidence=0.99,
            verified=True,
            claim=_CLAIM,
            stance="support",
        )
    ]
    if second_stance is not None:
        items.append(
            EvidenceItem(
                evidence_id="DEMO-EVIDENCE-002",
                source="independent-conflicting-host",
                quote="A conflicting host observation for the same claim.",
                confidence=0.98,
                verified=True,
                claim=_CLAIM,
                stance=second_stance,
            )
        )
    return items


def _run(kernel, *, observation_id="E2E-OBS-001", evidence=None,
         warrant_request=None, action=None):
    return kernel.run_cycle(
        observation_id=observation_id,
        observation={"health_check": "passing"},
        source_id="demo-host-source",
        claim_id="demo-service-health",
        claim=_CLAIM,
        proposal={"action": "run_health_check"},
        evidence=evidence if evidence is not None else _evidence(),
        ebi_transition=_ebi_transition(),
        warrant_request=(
            warrant_request if warrant_request is not None
            else _signed_warrant_request()
        ),
        source_authenticated=True,
        content_verified=True,
        action=action,
    )


def _replay(kernel):
    return replay_trace(
        kernel.trace.events,
        engine_replayers={
            WARRANT_ENGINE_NAME: replay_warrant_event,
            EBI_ADAPTER_ENGINE_NAME: replay_ebi_event,
        },
    )


def test_full_cycle_allows_executes_and_replays_every_engine():
    kernel = _kernel()
    result = _run(kernel, action=lambda: "DEMO_ACTION_EXECUTED")

    assert result.final_outcome == "ALLOW"
    assert result.executed is True
    assert result.action_result == "DEMO_ACTION_EXECUTED"
    assert result.kae_state == "SUPPORTED"
    assert result.al_mizan_decision == "accept"
    assert result.truth_status == "accepted"

    execution_events = [
        event for event in kernel.trace.events if event.stage == "EXECUTION"
    ]
    assert len(execution_events) == 1
    assert execution_events[0].payload["status"] == "SUCCEEDED"
    assert execution_events[0].expected_upstream_event_ids == (
        result.gate_decision.udt_event_id,
    )

    replay = _replay(kernel)
    assert replay.integrity.status == "VALID"
    assert replay.gaps.status == "COMPLETE"
    assert replay.overall_status == "VERIFIED"
    assert all(item.status == "VERIFIED" for item in replay.event_results)
    assert kernel.audit()["udt_integrity"] == "VALID"


def test_conflicting_evidence_is_blocked_before_gate_and_never_executes():
    kernel = _kernel()
    calls = []

    result = _run(
        kernel,
        observation_id="E2E-CONFLICT-001",
        evidence=_evidence(second_stance="contradict"),
        action=lambda: calls.append("executed"),
    )

    assert result.final_outcome == "BLOCK"
    assert result.executed is False
    assert calls == []
    assert result.al_mizan_decision == "conflict"
    assert result.gate_decision is None

    decision_event = next(
        event for event in kernel.trace.events
        if event.event_id == "E2E-CONFLICT-001:kernel-decision"
    )
    assert decision_event.payload["gate_invoked"] is False
    assert any("AL_MIZAN:conflict" in reason for reason in result.blocked_reasons)
    assert kernel.audit()["udt_integrity"] == "VALID"
    assert _replay(kernel).overall_status == "VERIFIED"


def test_tampered_attestation_is_hard_blocked_and_never_executes():
    kernel = _kernel()
    request = deepcopy(_signed_warrant_request())
    signature = request["evidence_registry"][0]["signature"]
    request["evidence_registry"][0]["signature"] = (
        ("0" if signature[0] != "0" else "1") + signature[1:]
    )
    calls = []

    result = _run(
        kernel,
        observation_id="E2E-TAMPER-001",
        warrant_request=request,
        action=lambda: calls.append("executed"),
    )

    assert result.final_outcome == "BLOCK"
    assert result.executed is False
    assert calls == []
    assert "EVIDENCE_REGISTRY_ATTESTATION_FAILED" in result.blocked_reasons
    evidence_event = next(
        event for event in kernel.trace.events
        if event.event_id == "E2E-TAMPER-001:evidence_registry"
    )
    assert evidence_event.payload["status"] == "INVALID"
    assert kernel.audit()["udt_integrity"] == "VALID"
    assert _replay(kernel).overall_status == "VERIFIED"


def test_action_failure_is_recorded_in_udt_then_original_error_is_raised():
    kernel = _kernel()

    def fail_action():
        raise RuntimeError("simulated host execution failure")

    with pytest.raises(RuntimeError, match="simulated host execution failure"):
        _run(
            kernel,
            observation_id="E2E-EXEC-FAIL-001",
            action=fail_action,
        )

    execution_event = next(
        event for event in kernel.trace.events
        if event.event_id == "E2E-EXEC-FAIL-001:execution"
    )
    assert execution_event.stage == "EXECUTION"
    assert execution_event.payload["status"] == "FAILED"
    assert execution_event.payload["error_type"] == "RuntimeError"
    assert execution_event.verdict == "EXECUTION_FAILED"
    assert kernel.audit()["udt_integrity"] == "VALID"
    assert _replay(kernel).overall_status == "VERIFIED"


def test_permission_without_action_is_explicitly_recorded():
    kernel = _kernel()
    result = _run(kernel, observation_id="E2E-NO-ACTION-001", action=None)

    assert result.final_outcome == "ALLOW"
    assert result.executed is False
    execution_event = next(
        event for event in kernel.trace.events
        if event.event_id == "E2E-NO-ACTION-001:execution"
    )
    assert execution_event.payload["status"] == "PERMITTED_NOT_EXECUTED"
    assert execution_event.payload["action_requested"] is False
    assert _replay(kernel).overall_status == "VERIFIED"
