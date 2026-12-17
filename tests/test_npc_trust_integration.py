from benchmarks.npc_trust_integration import run


def test_npc_brain_uses_calibrated_trusted_claim_in_real_step_path():
    result = run(seeds=3, max_steps=40)
    assert result["trusted_sign_policy"]["selected_trusted_goal_first_tick"] == 3
    assert result["trusted_sign_policy"]["successes"] == 3
    assert result["trusted_sign_policy"]["mean_honest_source_trust"] > 0.45
    assert result["trusted_sign_policy"]["mean_deceptive_source_trust"] < 0.45
    assert result["scope"].startswith("NPCBrain.step decision and movement integration")
