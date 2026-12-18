import pytest

from sentience.covenant import CovenantKernel


def _kernel():
    return CovenantKernel("adapter.test", "npc", session_id="session-1")


def _verified_observation(kernel, oid="obs-1", integrity="VERIFIED"):
    return kernel.observe(
        oid, "sensor-A", "SENSOR", "state.v1", {"position": [1, 2]},
        {
            "origin_id": "sensor-A",
            "transformation_chain": [],
            "integrity_status": integrity,
        },
        observed_sequence=1,
        monotonic_time_ns=10,
        declared_confidence=0.99,
    )


def _proposal(kernel, decision_id="decision-1", oid="obs-1"):
    return kernel.propose(
        decision_id, [oid], "npc.move", 1, {"direction": "north"},
        "npc-policy-v1", evidence_refs=[oid], monotonic_time_ns=20,
    )


def test_observation_and_proposal_are_recorded_and_audit_chain_verifies():
    kernel = _kernel()
    _verified_observation(kernel)
    _proposal(kernel)
    verdict = kernel.verify("decision-1", monotonic_time_ns=30)
    assert verdict.status == "ALLOW"
    assert verdict.required_adapter_response == "NONE"
    assert [event.event_kind for event in kernel.audit_events] == [
        "OBSERVATION", "PROPOSAL", "VERDICT"
    ]
    assert kernel.verify_audit_chain()


def test_unknown_provenance_is_indeterminate_not_allowed():
    kernel = _kernel()
    _verified_observation(kernel, integrity="UNKNOWN")
    _proposal(kernel)
    verdict = kernel.verify("decision-1", monotonic_time_ns=30)
    assert verdict.status == "INDETERMINATE"
    assert verdict.required_adapter_response == "REQUEST_HUMAN_REVIEW"


def test_failed_provenance_is_rejected():
    kernel = _kernel()
    _verified_observation(kernel, integrity="FAILED")
    _proposal(kernel)
    verdict = kernel.verify("decision-1", monotonic_time_ns=30)
    assert verdict.status == "REJECT"
    assert verdict.required_adapter_response == "ABORT"


def test_proposal_must_reference_observations_in_same_session():
    kernel = _kernel()
    with pytest.raises(ValueError, match="unknown observation"):
        _proposal(kernel)


def test_duplicate_observation_decision_and_verdict_are_rejected():
    kernel = _kernel()
    _verified_observation(kernel)
    with pytest.raises(ValueError, match="duplicate observation"):
        _verified_observation(kernel)
    _proposal(kernel)
    with pytest.raises(ValueError, match="duplicate decision"):
        _proposal(kernel)
    kernel.verify("decision-1", monotonic_time_ns=30)
    with pytest.raises(ValueError, match="already has a verdict"):
        kernel.verify("decision-1", monotonic_time_ns=40)


def test_payloads_reject_nan_and_enforce_size_limit():
    kernel = CovenantKernel("a", "npc", max_payload_bytes=256)
    with pytest.raises(ValueError):
        kernel.observe(
            "obs", "sensor", "SENSOR", "state", {"x": float("nan")},
            {"integrity_status": "VERIFIED"}, observed_sequence=1,
            monotonic_time_ns=1,
        )
    with pytest.raises(ValueError, match="exceeds max_payload_bytes"):
        kernel.observe(
            "obs", "sensor", "SENSOR", "state", {"text": "x" * 300},
            {"integrity_status": "VERIFIED"}, observed_sequence=1,
            monotonic_time_ns=1,
        )


def test_audit_chain_detects_tampering():
    kernel = _kernel()
    _verified_observation(kernel)
    _proposal(kernel)
    kernel.verify("decision-1", monotonic_time_ns=30)
    assert kernel.verify_audit_chain()
    original = kernel._audit[1]
    from dataclasses import replace
    kernel._audit[1] = replace(original, event_kind="DISPATCH")
    assert not kernel.verify_audit_chain()


def test_declared_confidence_is_not_used_as_provenance_proof():
    kernel = _kernel()
    kernel.observe(
        "obs-1", "model-A", "MODEL", "claim.v1", {"claim": "x"},
        {"integrity_status": "UNKNOWN"}, observed_sequence=1,
        monotonic_time_ns=1, declared_confidence=1.0,
    )
    _proposal(kernel)
    assert kernel.verify("decision-1", monotonic_time_ns=30).status == "INDETERMINATE"



def test_returned_records_do_not_mutate_kernel_state():
    kernel = _kernel()
    observation = _verified_observation(kernel)
    observation["provenance"]["integrity_status"] = "FAILED"
    _proposal(kernel)
    assert kernel.verify("decision-1", monotonic_time_ns=30).status == "ALLOW"


def test_monotonic_timestamp_cannot_move_backwards_or_consume_sequence():
    kernel = _kernel()
    _verified_observation(kernel)
    with pytest.raises(ValueError, match="must not move backwards"):
        kernel.propose(
            "decision-1", ["obs-1"], "npc.move", 1, {"direction": "north"},
            "npc-policy-v1", monotonic_time_ns=9,
        )
    _proposal(kernel)
    assert [event.audit_sequence for event in kernel.audit_events] == [1, 2]
    assert kernel.verify_audit_chain()
