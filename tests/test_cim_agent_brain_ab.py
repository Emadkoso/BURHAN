from benchmarks.cim_agent_brain_ab import run_ab


def test_agent_brain_cim_ab_exercises_tool_loop_and_reports_earlier_synthetic_candidate():
    result = run_ab()
    assert result["earlier_candidate_reported"] is True
    assert result["without_cim"]["tool_successes"] == 0
    assert result["with_cim"]["tool_successes"] == 2
    assert result["with_cim"]["model_calls"] == 3
    assert result["without_cim"]["response"] == "local_alert_at_tick_2"
    assert result["with_cim"]["response"] == "cascade_candidate_at_tick_1"
