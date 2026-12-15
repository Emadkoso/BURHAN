from benchmarks.agent_brain_paired import normalize, summarize, paired_comparison


def test_normalize_collapses_real_whitespace():
    assert normalize("  ORCHID-742\n\t") == "orchid-742"


def test_summary_reports_mean_median_p95_and_errors():
    rows = [
        {"condition": "sentience_agent_brain", "success": True,
         "latency_seconds": 1.0, "end_to_end_latency_seconds": 2.0},
        {"condition": "sentience_agent_brain", "success": False,
         "latency_seconds": 3.0, "end_to_end_latency_seconds": 4.0,
         "error": "provider error"},
        {"condition": "raw_model_agent", "success": True,
         "latency_seconds": 2.0, "end_to_end_latency_seconds": 2.0},
        {"condition": "raw_model_agent", "success": True,
         "latency_seconds": 4.0, "end_to_end_latency_seconds": 4.0},
    ]
    result = summarize(rows)
    brain = result["sentience_agent_brain"]
    assert brain["trials"] == 2
    assert brain["success_rate"] == 0.5
    assert brain["latency_mean_seconds"] == 2.0
    assert brain["latency_median_seconds"] == 2.0
    assert brain["latency_p95_seconds"] == 3.0
    assert brain["errors"] == 1


def test_paired_comparison_uses_case_and_repetition_keys():
    rows = [
        {"case": "tool_use", "repetition": 1,
         "condition": "sentience_agent_brain", "provider_used": "openrouter",
         "model_used": "test-model", "success": True, "latency_seconds": 3.0},
        {"case": "tool_use", "repetition": 1,
         "condition": "raw_model_agent", "provider_used": "openrouter",
         "model_used": "test-model", "success": False, "latency_seconds": 5.0},
    ]
    result = paired_comparison(rows)
    assert result["tool_use"] == [{
        "repetition": 1,
        "provider_used_sentience": "openrouter",
        "provider_used_raw": "openrouter",
        "model_used_sentience": "test-model",
        "model_used_raw": "test-model",
        "invalid_pair": False,
        "success_delta": 1,
        "latency_delta_seconds": -2.0,
    }]


def test_paired_comparison_excludes_provider_or_model_mismatch():
    rows = [
        {"case": "tool_use", "repetition": 1,
         "condition": "sentience_agent_brain", "provider_used": "groq",
         "model_used": "model-a", "success": True, "latency_seconds": 3.0},
        {"case": "tool_use", "repetition": 1,
         "condition": "raw_model_agent", "provider_used": "openrouter",
         "model_used": "model-b", "success": False, "latency_seconds": 5.0},
    ]
    result = paired_comparison(rows)
    assert result["tool_use"] == []


def test_paired_comparison_excludes_missing_attribution():
    rows = [
        {"case": "tool_use", "repetition": 1,
         "condition": "sentience_agent_brain", "success": True, "latency_seconds": 3.0},
        {"case": "tool_use", "repetition": 1,
         "condition": "raw_model_agent", "success": False, "latency_seconds": 5.0},
    ]
    result = paired_comparison(rows)
    assert result["tool_use"] == []


def test_sanitize_error_redacts_provider_credential():
    from benchmarks.agent_brain_paired import sanitize_error

    detail = sanitize_error(RuntimeError("request failed: Bearer secret-value"), "secret-value")
    assert "secret-value" not in detail
    assert "[REDACTED]" in detail


def test_decode_accepts_markdown_fenced_json_and_parameters_alias():
    from benchmarks.agent_brain_paired import decode

    raw = 'Here is the result:\n```json\n{"response":"green","tool_call":{"name":"get_status","parameters":{"project":"SENTIENCE"}}}\n```'
    parsed = decode(raw)
    assert parsed["response"] == "green"
    assert parsed["tool_call"]["arguments"] == {"project": "SENTIENCE"}


def test_decode_accepts_function_envelope_and_string_arguments():
    from benchmarks.agent_brain_paired import decode

    parsed = decode('{"content":"done","tool_call":{"function":{"name":"get_status","arguments":"{\\"project\\":\\"SENTIENCE\\"}"}}}')
    assert parsed["response"] == "done"
    assert parsed["tool_call"] == {
        "name": "get_status", "arguments": {"project": "SENTIENCE"}
    }


def test_decode_keeps_plain_text_as_non_tool_response():
    from benchmarks.agent_brain_paired import decode

    parsed = decode("ordinary model response")
    assert parsed == {"response": "ordinary model response", "tool_call": None}
