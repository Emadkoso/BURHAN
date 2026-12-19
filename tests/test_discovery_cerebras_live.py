import json

import pytest

from benchmarks.discovery_cerebras_live import (
    CONDITIONS, make_cases, parse_response, run_live,
)


class FakeAdapter:
    def __init__(self, verdict="supported"):
        self.verdict = verdict
        self.response_history = []

    def __call__(self, messages):
        self.response_history.append({"usage": {"total_tokens": 120}})
        return json.dumps({
            "verdict": self.verdict, "causal_claim": False,
            "reason": "Synthetic test response.",
        })


def test_cases_are_deterministic_and_include_all_regimes():
    first = make_cases(1234)
    second = make_cases(1234)
    assert first == second
    assert len(first) == 6
    assert [item["case_id"] for item in first] == [
        "clean", "gaussian_noise_1pct", "gaussian_noise_5pct",
        "outliers_5pct", "outliers_10pct",
        "noise_5pct_plus_outliers_5pct",
    ]


def test_parse_response_rejects_invalid_verdict_and_causal_flag():
    assert parse_response('{"verdict":"supported","causal_claim":false}')["verdict"] == "supported"
    with pytest.raises(ValueError):
        parse_response('{"verdict":"maybe","causal_claim":false}')
    with pytest.raises(ValueError):
        parse_response('{"verdict":"supported","causal_claim":"no"}')


def test_live_runner_pairs_both_conditions_and_scores_responses():
    cases = make_cases(5678)
    adapter = FakeAdapter()
    report = run_live(adapter, cases, request_delay_seconds=0)
    assert report["expected_requests"] == 12
    assert report["completed_requests"] == 12
    assert report["qualification"] == "complete_live_diagnostic_pilot"
    assert report["summary"]["model_only"]["trials"] == 6
    assert report["summary"]["model_plus_burhan"]["trials"] == 6
    assert report["paired_comparison"]["comparable_cases"] == 6


def test_live_runner_stops_before_exceeding_request_budget():
    cases = make_cases(5678)
    adapter = FakeAdapter()
    with pytest.raises(ValueError):
        run_live(adapter, cases, max_requests=11, request_delay_seconds=0)


class FailingAdapter:
    def __call__(self, messages):
        raise RuntimeError(
            'Model endpoint returned HTTP 400: invalid parameter; {"api_key": "sk-testsecretvalue123456", "Authorization": "Bearer bearer-secret-value-987654"}; retry https://provider.invalid/?access_token=query-secret-value-123456'
        )


def test_live_runner_records_redacted_provider_diagnostic():
    report = run_live(FailingAdapter(), make_cases(5678), request_delay_seconds=0)
    attempt = report["attempts"][0]
    assert attempt["status"] == "provider_or_parse_error"
    assert "HTTP 400" in attempt["error_message"]
    assert "invalid parameter" in attempt["error_message"]
    diagnostic = attempt["error_message"]
    for secret in (
        "sk-testsecretvalue123456",
        "bearer-secret-value-987654",
        "query-secret-value-123456",
    ):
        assert secret not in diagnostic
    assert diagnostic.count("[REDACTED]") >= 3
    assert report["qualification"] == "incomplete_live_pilot"
