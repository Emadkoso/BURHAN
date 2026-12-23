from benchmarks.shared_cognitive_cycle_cross_runtime import run_suite


def test_matched_cognitive_cycle_is_consistent_across_all_three_runtimes():
    report = run_suite(repeats=3)
    assert report["mode"] == "offline_deterministic"
    assert set(report["runtimes"]) == {"agent", "npc", "robot"}
    for result in report["runtimes"].values():
        assert result["native_decisions_with_feedback"] == 3
        assert result["decision_accuracy"]["total_correct"] == 9
        assert result["decision_accuracy"]["total_expected"] == 9
        assert result["memory_policy"]["supported_values_stored"] == 3
        assert result["memory_policy"]["conflicted_values_withheld_on_read"] == 3
        assert result["audit"]["cycle_ledger_valid"] is True
        assert result["audit"]["evidence"]["ledger_valid"] is True
        assert result["latency_ms"]["median"] >= 0
        assert result["latency_ms"]["p95"] >= result["latency_ms"]["median"]
