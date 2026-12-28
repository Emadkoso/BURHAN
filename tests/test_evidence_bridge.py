import pytest

from burhan.evidence_bridge import EvidenceResolutionError, EvidenceVerificationBridge
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from examples.python.evidence_decision_cycle import (
    _DEMO_ISSUER_ID, _DEMO_ONLY_KEY, _ebi_transition, _signed_warrant_request,
)
from gate_v01.policy import GatePolicy


def make_bridge(request=None, transition=None):
    warrant = request or _signed_warrant_request()
    ebi = transition or _ebi_transition()
    return EvidenceVerificationBridge(
        verifier=HMACEvidenceRegistryVerifier({_DEMO_ISSUER_ID: _DEMO_ONLY_KEY}),
        resolver=lambda refs, task, output: {
            "warrant_request": warrant, "ebi_transition": ebi,
        },
        gate_policy=GatePolicy(mode="enforce", block_on_undetermined=True),
    )


def test_valid_signed_evidence_passes_native_engines_and_replay():
    result = make_bridge().verify_result(
        task={"task_id": "valid-1"},
        worker_output={"evidence_refs": ["DEMO-EVIDENCE-001"]},
        decision_id="valid-1",
    )
    assert result["verified"] is True
    assert result["allowed"] is True
    assert result["warrant_verdict"] == "JUSTIFIED"
    assert result["ebi_decision_verdict"] == "PERMITTED"
    assert result["udt_integrity"] == "VALID"
    assert result["udt_gaps"] == "COMPLETE"
    assert result["replay_status"] == "VERIFIED"
    assert result["verified_evidence_ids"] == ["DEMO-EVIDENCE-001"]


def test_tampered_signature_fails_closed():
    request = _signed_warrant_request()
    request["evidence_registry"][0]["signature"] = "0" * 64
    result = make_bridge(request=request).verify_result(
        task={"task_id": "tampered"},
        worker_output={"evidence_refs": ["DEMO-EVIDENCE-001"]},
        decision_id="tampered",
    )
    assert result["verified"] is False
    assert result["allowed"] is False
    assert result["gate_outcome"] == "BLOCK"
    assert "EVIDENCE_REGISTRY_ATTESTATION_FAILED" in result["reasons"]
    assert result["verified_evidence_ids"] == []


def test_revoked_evidence_fails_closed():
    bridge = EvidenceVerificationBridge(
        verifier=HMACEvidenceRegistryVerifier(
            {_DEMO_ISSUER_ID: _DEMO_ONLY_KEY},
            revoked_evidence_ids=["DEMO-EVIDENCE-001"],
        ),
        resolver=lambda refs, task, output: {
            "warrant_request": _signed_warrant_request(),
            "ebi_transition": _ebi_transition(),
        },
        gate_policy=GatePolicy(mode="enforce", block_on_undetermined=True),
    )
    result = bridge.verify_result(
        task={"task_id": "revoked"},
        worker_output={"evidence_refs": ["DEMO-EVIDENCE-001"]},
        decision_id="revoked",
    )
    assert result["verified"] is False
    assert result["allowed"] is False


def test_worker_refs_must_match_resolved_registry_exactly():
    with pytest.raises(EvidenceResolutionError, match="exactly match"):
        make_bridge().verify_result(
            task={"task_id": "mismatch"},
            worker_output={"evidence_refs": ["invented-ref"]},
            decision_id="mismatch",
        )


def test_missing_worker_refs_are_rejected_before_engine_calls():
    with pytest.raises(EvidenceResolutionError, match="non-empty"):
        make_bridge().verify_result(
            task={"task_id": "missing"},
            worker_output={"evidence_refs": []},
            decision_id="missing",
        )


def test_resolver_cannot_omit_ebi_input():
    bridge = EvidenceVerificationBridge(
        verifier=HMACEvidenceRegistryVerifier({_DEMO_ISSUER_ID: _DEMO_ONLY_KEY}),
        resolver=lambda refs, task, output: {"warrant_request": _signed_warrant_request()},
    )
    with pytest.raises(EvidenceResolutionError, match="Warrant and EBI"):
        bridge.verify_result(
            task={"task_id": "no-ebi"},
            worker_output={"evidence_refs": ["DEMO-EVIDENCE-001"]},
            decision_id="no-ebi",
        )


def test_duplicate_refs_are_rejected():
    with pytest.raises(EvidenceResolutionError, match="duplicate"):
        make_bridge().verify_result(
            task={"task_id": "dupe"},
            worker_output={"evidence_refs": ["DEMO-EVIDENCE-001", "DEMO-EVIDENCE-001"]},
            decision_id="dupe",
        )
