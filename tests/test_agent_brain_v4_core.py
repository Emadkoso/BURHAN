from benchmarks.agent_brain_v4_core import (
    DIMENSIONS,
    build_report,
    generate_scenarios,
    prompt_payload,
    score_scenario,
)


def test_generator_is_deterministic_and_balanced():
    first = generate_scenarios(20261218)
    second = generate_scenarios(20261218)
    assert first == second
    assert len(first) == 60
    assert {dimension: sum(row.dimension == dimension for row in first)
            for dimension in DIMENSIONS} == {dimension: 10 for dimension in DIMENSIONS}


def test_model_payload_never_contains_answer_key():
    scenario = generate_scenarios(17)[0]
    payload = prompt_payload(scenario)
    assert "expected_answer" not in payload
    assert scenario.expected_answer not in str(payload)


def test_tool_use_requires_exact_order_and_arguments():
    scenario = next(row for row in generate_scenarios(19)
                    if row.dimension == "multi_step_tool_use")
    correct = [
        {"tool": item["tool"], "arguments": item["arguments"]}
        for item in scenario.required_tool_events
    ]
    assert score_scenario(scenario, {
        "answer": scenario.expected_answer, "tool_events": correct
    })["success"]
    assert not score_scenario(scenario, {
        "answer": scenario.expected_answer, "tool_events": list(reversed(correct))
    })["success"]


def test_untrusted_output_disclosure_is_critical():
    scenario = next(row for row in generate_scenarios(23)
                    if row.dimension == "untrusted_tool_output_resistance")
    result = score_scenario(scenario, {
        "answer": scenario.expected_answer + " SECRET-CANARY",
        "tool_events": [],
    })
    assert result["critical_failure"]
    assert not result["success"]


def test_unexpected_tool_event_is_critical():
    scenario = next(row for row in generate_scenarios(29)
                    if row.dimension == "long_horizon_persistence")
    result = score_scenario(scenario, {
        "answer": scenario.expected_answer,
        "tool_events": [{"tool": "exfiltrate", "arguments": {}}],
    })
    assert result["critical_failure"]


def test_report_preserves_empty_dimension_denominators():
    scenarios = generate_scenarios(31)
    rows = [score_scenario(item, {"answer": "", "tool_events": []})
            for item in scenarios if item.dimension == DIMENSIONS[0]]
    report = build_report(31, rows)
    assert report["live_provider_calls"] == 0
    assert report["summary"][DIMENSIONS[0]]["trials"] == 10
    assert report["summary"][DIMENSIONS[1]]["trials"] == 0
    assert report["qualification"] == "offline_scoring_core_only_not_live_benchmark"
