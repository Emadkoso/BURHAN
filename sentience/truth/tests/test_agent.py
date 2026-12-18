from sentience.truth import Claim, Evidence, EvidenceBundle, TruthVerdict
from sentience.truth.agent import AgentTruthVerifier


def _evidence(sequence, content, confidence=0.95, source_id="tool-run"):
    return Evidence({
        "observation_id": "agent-obs-%s" % sequence,
        "source_id": source_id,
        "source_kind": "TOOL",
        "observed_sequence": sequence,
        "content_type": "tool_result.v1",
        "content": content,
        "provenance": {"integrity_status": "FAILED"},
        "declared_confidence": confidence,
        "calibration_profile_id": None,
    })


def _bundle(*items):
    return EvidenceBundle(list(items), domain="agent", adapter_id="agent-tools")


def _claim(file="X", content="Y", source_id="claim-author"):
    return Claim({"file": file, "content": content}, "file_content", source_id)


def test_matching_tool_result_returns_true():
    evidence = _bundle(_evidence(1, {"file": "X", "content": "Y"}))
    assert AgentTruthVerifier().verify(_claim(), evidence) is TruthVerdict.TRUE


def test_conflicting_file_content_returns_false():
    evidence = _bundle(_evidence(1, {"file": "X", "content": "Z"}))
    assert AgentTruthVerifier().verify(_claim(), evidence) is TruthVerdict.FALSE


def test_different_file_returns_false():
    evidence = _bundle(_evidence(1, {"file": "Z", "content": "Y"}))
    assert AgentTruthVerifier().verify(_claim(), evidence) is TruthVerdict.FALSE


def test_empty_tool_result_returns_unknown():
    assert AgentTruthVerifier().verify(_claim(), _bundle(_evidence(1, {}))) is TruthVerdict.UNKNOWN


def test_failed_tool_execution_returns_unknown():
    result = {"status": "failed", "error": "tool unavailable"}
    assert AgentTruthVerifier().verify(_claim(), _bundle(_evidence(1, result, 0.5))) is TruthVerdict.UNKNOWN


def test_missing_evidence_returns_unknown():
    assert AgentTruthVerifier().verify(_claim(), _bundle()) is TruthVerdict.UNKNOWN


def test_low_confidence_tool_result_returns_unknown():
    evidence = _bundle(_evidence(1, {"file": "X", "content": "Y"}, 0.6))
    assert AgentTruthVerifier().verify(_claim(), evidence) is TruthVerdict.UNKNOWN


def test_confidence_above_threshold_allows_comparison():
    evidence = _bundle(_evidence(1, {"status": "success", "result": {"file": "X", "content": "Y"}}, 0.8))
    assert AgentTruthVerifier().verify(_claim(), evidence) is TruthVerdict.TRUE


def test_latest_tool_result_overrides_older_result():
    old = _evidence(10, {"file": "X", "content": "Y"})
    latest = _evidence(50, {"file": "X", "content": "Z"})
    assert AgentTruthVerifier().verify(_claim(), _bundle(old, latest)) is TruthVerdict.FALSE


def test_contract_and_verdict_ignore_claim_source_and_provenance():
    verifier = AgentTruthVerifier()
    assert verifier.supports_claim_type("file_content") is True
    assert verifier.supports_claim_type("cell_state") is False
    evidence = _bundle(_evidence(1, {"file": "X", "content": "Y"}, source_id="untrusted-tool"))
    assert verifier.verify(_claim(source_id="liar"), evidence) is TruthVerdict.TRUE


def test_conflicting_observations_with_equal_latest_sequence_return_unknown():
    first = _evidence(5, {"file": "X", "content": "Y"})
    second = _evidence(5, {"file": "X", "content": "Z"}, source_id="other-tool-run")
    assert AgentTruthVerifier().verify(_claim(), _bundle(first, second)) is TruthVerdict.UNKNOWN


def test_equal_latest_sequence_is_ambiguous_even_if_input_order_is_reversed():
    first = _evidence(5, {"file": "X", "content": "Y"})
    second = _evidence(5, {"file": "X", "content": "Z"}, source_id="other-tool-run")
    verifier = AgentTruthVerifier()
    assert verifier.verify(_claim(), _bundle(first, second)) is TruthVerdict.UNKNOWN
    assert verifier.verify(_claim(), _bundle(second, first)) is TruthVerdict.UNKNOWN


def test_equal_latest_sequence_returns_unknown_even_when_tool_results_agree():
    content = {"file": "X", "content": "Y"}
    first = _evidence(5, content)
    second = _evidence(5, content, source_id="other-tool-run")
    assert AgentTruthVerifier().verify(_claim(), _bundle(first, second)) is TruthVerdict.UNKNOWN
