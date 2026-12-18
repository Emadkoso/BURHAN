import pytest

from sentience.covenant import CovenantKernel


def _kernel(domain="npc"):
    return CovenantKernel("adapter.test", domain, session_id="session-1")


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


def _proposal(kernel, decision_id="decision-1", oid="obs-1", action_type="npc.move"):
    return kernel.propose(
        decision_id, [oid], action_type, 1, {"direction": "north"},
        "domain-policy-v1", evidence_refs=[oid], monotonic_time_ns=20,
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
    from dataclasses import replace
    kernel._audit[1] = replace(kernel._audit[1], event_kind="DISPATCH")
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


def test_empty_and_malformed_inputs_are_rejected():
    with pytest.raises(ValueError, match="adapter_id"):
        CovenantKernel("", "npc")
    kernel = _kernel()
    with pytest.raises(ValueError, match="source_kind"):
        kernel.observe(
            "obs-bad", "sensor", "UNKNOWN_KIND", "state", {},
            {"integrity_status": "VERIFIED"}, observed_sequence=1,
            monotonic_time_ns=1,
        )
    with pytest.raises(ValueError, match="integrity_status"):
        kernel.observe(
            "obs-bad", "sensor", "SENSOR", "state", {},
            {"integrity_status": "MAYBE"}, observed_sequence=1,
            monotonic_time_ns=1,
        )


def test_same_kernel_contract_is_usable_by_npc_and_agent_adapters():
    outcomes = []
    for domain, action_type in (("npc", "npc.move"), ("agent", "agent.tool_call")):
        kernel = _kernel(domain)
        _verified_observation(kernel)
        _proposal(kernel, action_type=action_type)
        outcomes.append(kernel.verify("decision-1", monotonic_time_ns=30).status)
    assert outcomes == ["ALLOW", "ALLOW"]


def test_verdict_is_deterministic_across_1000_identical_runs():
    outcomes = []
    for _ in range(1000):
        kernel = _kernel()
        _verified_observation(kernel)
        _proposal(kernel)
        verdict = kernel.verify("decision-1", monotonic_time_ns=30)
        outcomes.append((verdict.status, verdict.required_adapter_response,
                         tuple((c["invariant_id"], c["result"], c["explanation_code"])
                               for c in verdict.checks)))
    assert len(set(outcomes)) == 1


def test_provenance_rejects_broken_parent_reference_and_self_cycle():
    kernel = _kernel()
    with pytest.raises(ValueError, match="does not resolve"):
        kernel.observe(
            "child", "sensor", "SENSOR", "state", {},
            {"integrity_status": "VERIFIED", "parent_observation_ids": ["missing"]},
            observed_sequence=1, monotonic_time_ns=1,
        )
    with pytest.raises(ValueError, match="cycle"):
        kernel.observe(
            "self", "sensor", "SENSOR", "state", {},
            {"integrity_status": "VERIFIED", "parent_observation_ids": ["self"]},
            observed_sequence=1, monotonic_time_ns=1,
        )


def test_provenance_chain_accepts_depth_10_and_rejects_depth_11():
    kernel = _kernel()
    for depth in range(1, 11):
        provenance = {"integrity_status": "VERIFIED"}
        if depth > 1:
            provenance["parent_observation_ids"] = ["obs-%d" % (depth - 1)]
        kernel.observe(
            "obs-%d" % depth, "sensor", "SENSOR", "state", {"depth": depth},
            provenance, observed_sequence=depth, monotonic_time_ns=depth,
        )
    with pytest.raises(ValueError, match="maximum depth of 10"):
        kernel.observe(
            "obs-11", "sensor", "SENSOR", "state", {"depth": 11},
            {"integrity_status": "VERIFIED", "parent_observation_ids": ["obs-10"]},
            observed_sequence=11, monotonic_time_ns=11,
        )


def test_provenance_rejects_duplicate_parent_references():
    kernel = _kernel()
    _verified_observation(kernel)
    with pytest.raises(ValueError, match="duplicate provenance parent"):
        kernel.observe(
            "child", "sensor", "SENSOR", "state", {},
            {"integrity_status": "VERIFIED",
             "parent_observation_ids": ["obs-1", "obs-1"]},
            observed_sequence=2, monotonic_time_ns=20,
        )
