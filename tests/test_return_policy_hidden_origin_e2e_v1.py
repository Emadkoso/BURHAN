"""Offline tests for the hidden-origin source-dependence diagnostic."""
from benchmarks import return_policy_hidden_origin_e2e_v1 as scenario


def test_hidden_origin_diagnostic_exposes_current_al_mizan_behavior(monkeypatch):
    monkeypatch.setattr(scenario, "_gemini_probe", lambda model, timeout: {
        "prompt_messages": [], "raw_response": '{"documents":[]}',
        "response_metadata": [], "model_output_trusted": False,
    })
    report = scenario.run_suite("offline-test-model", 1.0)
    kernel = report["hidden_origin_kernel_result"]
    assert report["scenario"]["official_14_day_policy_in_kernel_input"] is False
    assert report["scenario"]["contradicting_evidence_in_kernel_input"] is False
    assert report["scenario"]["lineage_edges_in_kernel_input"] is False
    assert report["scenario"]["kernel_input_evidence_count"] == 6
    assert kernel["al_mizan_decision"] == "accept"
    assert report["interpretation"]["hidden_origin_detection"] == "NOT_DETECTED"
    assert report["diagnostic_status"] == "CAPABILITY_GAP_EXPOSED"
    assert report["acceptance"]["gemini_output_untrusted"] is True
    assert report["acceptance"]["udt_replay_verified"] is True


def test_explicit_host_supplied_lineage_edges_propagate_taint():
    result = scenario._known_lineage_primitive_probe()
    assert result["all_descendants_tainted"] is True
    assert result["automatic_origin_discovery_claimed"] is False
    assert result["taint_reasons"]["CS-NOTE"].startswith("DEPENDENCY_TAINTED:SALES-EMAIL")
    assert result["taint_reasons"]["INTERNAL-MEMO"].startswith("DEPENDENCY_TAINTED:SALES-EMAIL")
