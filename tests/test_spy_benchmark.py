from benchmarks.spy_benchmark import run


def test_spy_benchmark_reports_stochastic_sources_and_real_npcbrain_path():
    result = run(seeds=20)
    assert result["benchmark"] == "spy_source_trust_calibration"
    assert result["seeds"] == 20
    assert set(result["mean_final_trust"]) == {
        "honest_70pct", "deceptive_20pct", "new_source", "drift_90_to_10pct"
    }
    assert result["npcbrain_step"]["total"] == 20
    assert 0 <= result["npcbrain_step"]["selected_trusted_claim_goal"] <= 20
    assert "does not measure end-to-end navigation" in " ".join(result["guardrails"])
