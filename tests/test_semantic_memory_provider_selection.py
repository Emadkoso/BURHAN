import csv

import pytest

from benchmarks.semantic_memory_holdout import (
    PinnedProviderChatAdapter,
    RunLevelProviderSelector,
    write_answerability_csv,
)


class FakeAdapter:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = 0

    def __call__(self, messages):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.result


@pytest.mark.parametrize(
    "error, expected",
    [
        (RuntimeError('Model endpoint returned HTTP 401: {"error":{"code":"invalid_api_key"}}'), False),
        (RuntimeError('Model endpoint returned HTTP 402: {"error":{"message":"Payment required"}}'), False),
        (RuntimeError('Model endpoint returned HTTP 403: {"error":{"message":"Permission denied"}}'), False),
        (RuntimeError('Model endpoint returned HTTP 422: {"error":{"message":"Invalid request"}}'), False),
        (RuntimeError('Model endpoint returned HTTP 429: {"error":{"code":"rate_limit_exceeded","message":"Rate limit"}}'), True),
        (RuntimeError('Model endpoint returned HTTP 429: {"error":{"code":"model_not_found","message":"Model not found"}}'), False),
        (RuntimeError('Model endpoint returned HTTP 503: unavailable'), True),
        (RuntimeError("Model endpoint connection failed: timeout"), True),
    ],
)
def test_provider_error_classification(error, expected):
    assert RunLevelProviderSelector._is_transient(error) is expected


def test_preflight_fallback_selects_one_provider_for_the_whole_run():
    first = FakeAdapter(error=RuntimeError(
        'Model endpoint returned HTTP 429: {"error":{"code":"rate_limit_exceeded"}}'
    ))
    second = FakeAdapter(result="READY")
    selector = RunLevelProviderSelector([
        {"name": "groq", "model": "model-a", "adapter": first},
        {"name": "cerebras", "model": "model-b", "adapter": second},
    ])

    selected = selector.select()

    assert selected["name"] == "cerebras"
    assert first.calls == 1
    assert second.calls == 1
    assert [item["preflight"] for item in selector.metrics()["preflight_attempts"]] == [
        "failed", "passed"
    ]


def test_pinned_provider_does_not_switch_after_run_starts():
    selected_adapter = FakeAdapter(error=RuntimeError(
        "Model endpoint returned HTTP 503: unavailable"
    ))
    pinned = PinnedProviderChatAdapter({
        "name": "groq", "model": "model-a", "adapter": selected_adapter
    })

    with pytest.raises(RuntimeError, match="HTTP 503"):
        pinned([{"role": "user", "content": "question"}])

    assert selected_adapter.calls == 1
    assert pinned.metrics()["fallback_during_evaluation"] is False
    assert pinned.metrics()["failed_evaluation_requests"] == 1


def test_csv_records_provider_and_model_per_query(tmp_path):
    output = tmp_path / "answerability.csv"
    write_answerability_csv(output, [{
        "query_id": 1,
        "query": "What is the project name?",
        "expected_id": "fact-03",
        "retrieved_ids": ["fact-03"],
        "accepted": True,
        "provider_used": "groq",
        "model_used": "model-a",
    }])

    with output.open(newline="", encoding="utf-8") as stream:
        row = next(csv.DictReader(stream))

    assert row["provider_used"] == "groq"
    assert row["model_used"] == "model-a"
    assert row["accepted"] == "True"
