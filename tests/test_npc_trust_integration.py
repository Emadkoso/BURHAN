from benchmarks.npc_trust_integration import run


def test_npc_brain_uses_calibrated_trusted_claim_in_real_step_path():
    result = run(seeds=3, max_steps=40)
    assert result["trusted_sign_policy"]["selected_trusted_goal_first_tick"] == 3
    assert result["trusted_sign_policy"]["successes"] == 3
    assert result["trusted_sign_policy"]["mean_honest_source_trust"] > 0.45
    assert result["trusted_sign_policy"]["mean_deceptive_source_trust"] < 0.45
    assert result["scope"].startswith("NPCBrain.step decision and movement integration")

    assert result["untrusted_sign_control"]["selected_trusted_goal_first_tick"] == 0
    assert result["untrusted_sign_control"]["successes"] == 0
    assert result["paired_success_test_vs_untrusted_signs"]["wins"] == 3
    assert result["paired_success_test_vs_untrusted_signs"]["losses"] == 0

    assert result["no_sign_control"]["outcomes"] == {
        "reached": 0, "died": 0, "timeout": 3
    }
    assert result["trusted_sign_policy"]["outcomes"] == {
        "reached": 3, "died": 0, "timeout": 0
    }


def test_npc_brain_drops_drifted_source_after_first_verified_contradiction():
    from benchmarks.npc_trust_integration import run_drift_adaptation

    result = run_drift_adaptation()
    assert result["verified_supports_before_drift"] == 6
    assert result["trust_before_drift"] >= 0.45
    assert result["first_tick_subgoal"] == "trusted_claim_goal"
    assert result["false_claims_verified"] == 1
    assert result["trust_after_first_contradiction"] < 0.45
    assert result["trusted_claims_remaining_from_source"] == 0
    assert result["adapted_within_five_verifications"] is True
