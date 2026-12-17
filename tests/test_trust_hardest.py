from benchmarks.trust_hardest_test import run


def test_trust_hardest_fixture_is_balanced_and_reports_all_outcomes():
    result = run(seeds=4, max_steps=400)
    assert result["benchmark"] == "trust_hardest_test"
    assert result["sign_design"]["claims_per_episode"] == 6
    assert result["sign_design"]["calibration_claims"] == 4
    assert result["sign_design"]["heldout_task_claims"] == 2
    assert result["sign_design"]["heldout_last_source_balance"] == {
        "honest_last": 2, "deceptive_last": 2
    }
    assert 20.0 <= result["world_density"]["interior_wall_pct"] <= 21.0
    assert 4.5 <= result["world_density"]["hazard_pct_of_interior"] <= 5.5
    for mode in ("plain", "trusting", "sentience"):
        summary = result["results"][mode]
        assert summary["reached"] + summary["died"] + summary["timeout"] == 4
        assert 0.0 <= summary["hazard_hits_per_episode"] <= 100.0
    assert (result["results"]["sentience"]["first_subgoal_counts"].get("trusted_claim_key", 0) + result["results"]["sentience"]["first_subgoal_counts"].get("key", 0)) == 4
