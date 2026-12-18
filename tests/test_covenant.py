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


def _lineage_observation(kernel, oid, parents=(), integrity="VERIFIED", sequence=1):
    provenance = {
        "origin_id": "source-" + oid,
        "integrity_status": integrity,
        "parent_observation_ids": list(parents),
    }
    return kernel.observe(
        oid, "source-" + oid, "SENSOR", "claim.v1", {"claim_id": oid},
        provenance, observed_sequence=sequence, monotonic_time_ns=sequence * 10,
    )


def test_failed_root_taints_verified_child_and_grandchild():
    kernel = _kernel()
    _lineage_observation(kernel, "root", integrity="FAILED", sequence=1)
    _lineage_observation(kernel, "child", parents=("root",), sequence=2)
    _lineage_observation(kernel, "grandchild", parents=("child",), sequence=3)
    kernel.propose(
        "decision-1", ["grandchild"], "npc.move", 1, {"direction": "north"},
        "npc-policy-v1", evidence_refs=["grandchild"], monotonic_time_ns=40,
    )

    verdict = kernel.verify("decision-1", monotonic_time_ns=50)

    assert verdict.status == "REJECT"
    assert verdict.required_adapter_response == "ABORT"
    assert [check["invariant_id"] for check in verdict.checks] == [
        "observation_provenance:root",
        "observation_provenance:child",
        "observation_provenance:grandchild",
    ]
    assert [check["result"] for check in verdict.checks] == ["FAIL", "PASS", "PASS"]


def test_unknown_intermediate_taints_verified_descendant_as_indeterminate():
    kernel = _kernel()
    _lineage_observation(kernel, "root", sequence=1)
    _lineage_observation(kernel, "middle", parents=("root",), integrity="UNKNOWN", sequence=2)
    _lineage_observation(kernel, "leaf", parents=("middle",), sequence=3)
    kernel.propose(
        "decision-1", ["leaf"], "npc.move", 1, {"direction": "north"},
        "npc-policy-v1", evidence_refs=["leaf"], monotonic_time_ns=40,
    )

    verdict = kernel.verify("decision-1", monotonic_time_ns=50)

    assert verdict.status == "INDETERMINATE"
    assert verdict.required_adapter_response == "REQUEST_HUMAN_REVIEW"
    assert [check["result"] for check in verdict.checks] == ["PASS", "UNKNOWN", "PASS"]


def test_failed_intermediate_taints_verified_descendant():
    kernel = _kernel()
    _lineage_observation(kernel, "root", sequence=1)
    _lineage_observation(kernel, "middle", parents=("root",), integrity="FAILED", sequence=2)
    _lineage_observation(kernel, "leaf", parents=("middle",), sequence=3)
    kernel.propose(
        "decision-1", ["leaf"], "agent.tool_call", 1, {"tool": "read"},
        "agent-policy-v1", evidence_refs=["leaf"], monotonic_time_ns=40,
    )

    assert kernel.verify("decision-1", monotonic_time_ns=50).status == "REJECT"


def test_tainted_evidence_ref_cannot_be_hidden_outside_decision_roots():
    kernel = _kernel()
    _lineage_observation(kernel, "good", sequence=1)
    _lineage_observation(kernel, "bad-root", integrity="FAILED", sequence=2)
    _lineage_observation(kernel, "bad-leaf", parents=("bad-root",), sequence=3)
    kernel.propose(
        "decision-1", ["good"], "agent.tool_call", 1, {"tool": "read"},
        "agent-policy-v1", evidence_refs=["good", "bad-leaf"], monotonic_time_ns=40,
    )

    verdict = kernel.verify("decision-1", monotonic_time_ns=50)

    assert verdict.status == "REJECT"
    assert "observation_provenance:bad-root" in [
        check["invariant_id"] for check in verdict.checks
    ]

def test_multi_node_provenance_cycle_is_rejected_by_verify():
    kernel = _kernel()
    _lineage_observation(kernel, "cycle-a", sequence=1)
    _lineage_observation(kernel, "cycle-b", sequence=2)
    _lineage_observation(kernel, "cycle-c", sequence=3)

    # Public observe() correctly prevents creating cycles. Inject a corrupted
    # persisted-state shape to prove verify() fails closed if storage is altered.
    kernel._observations["cycle-a"]["provenance"]["parent_observation_ids"] = ["cycle-c"]
    kernel._observations["cycle-b"]["provenance"]["parent_observation_ids"] = ["cycle-a"]
    kernel._observations["cycle-c"]["provenance"]["parent_observation_ids"] = ["cycle-b"]

    kernel.propose(
        "decision-cycle", ["cycle-a"], "npc.move", 1, {"direction": "north"},
        "npc-policy-v1", evidence_refs=["cycle-a"], monotonic_time_ns=40,
    )

    verdict = kernel.verify("decision-cycle", monotonic_time_ns=50)

    assert verdict.status == "REJECT"
    assert verdict.required_adapter_response == "ABORT"
    assert any(
        check["invariant_id"].startswith("provenance_cycle:")
        and check["result"] == "FAIL"
        and check["explanation_code"] == "PROVENANCE_CYCLE"
        for check in verdict.checks
    )


def test_evidence_refs_accept_observation_ids_not_claim_ids():
    kernel = _kernel()
    _lineage_observation(kernel, "observation-1", sequence=1)

    with pytest.raises(ValueError, match="evidence_refs must resolve"):
        kernel.propose(
            "decision-cross-claim", ["observation-1"], "npc.move", 1,
            {"direction": "north"}, "npc-policy-v1",
            evidence_refs=["claim-1"], monotonic_time_ns=20,
        )

