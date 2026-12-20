import pytest

from benchmarks.universal_v4_telemetry import ProviderTelemetry


class FakeAdapter:
    def __init__(self, result="ok", fail=False):
        self.calls = 0
        self.response_history = []
        self.result = result
        self.fail = fail

    def __call__(self, messages):
        self.calls += 1
        if self.fail:
            raise RuntimeError("provider unavailable")
        self.response_history.append({
            "model": "provider-returned-model",
            "usage": {"prompt_tokens": 12, "completion_tokens": 3},
        })
        return self.result


def test_provider_telemetry_records_trial_context_usage_and_model_identity():
    adapter = FakeAdapter()
    telemetry = ProviderTelemetry(adapter, requested_model="requested-model")
    telemetry.set_context(
        task_id="task-1", condition="burhan_assisted",
        repetition=2, stage="scored",
    )
    start = telemetry.snapshot()
    assert telemetry([{"role": "user", "content": "hello"}]) == "ok"
    records = telemetry.records_since(start)
    assert len(records) == adapter.calls == 1
    row = records[0]
    assert row["task_id"] == "task-1"
    assert row["condition"] == "burhan_assisted"
    assert row["stage"] == "scored"
    assert row["requested_model"] == "requested-model"
    assert row["returned_model"] == "provider-returned-model"
    assert row["provider_usage"] == {
        "prompt_tokens": 12, "completion_tokens": 3
    }
    assert row["prompt_bytes"] > 0
    assert row["estimated_prompt_tokens"] > 0
    assert row["latency_ms"] >= 0
    assert len(row["prompt_sha256"]) == 64
    assert "hello" not in str(row)


def test_provider_telemetry_marks_usage_unavailable_instead_of_inventing_it():
    telemetry = ProviderTelemetry(lambda messages: "plain text")
    telemetry.set_context(task_id="task-2", condition="raw_model")
    telemetry([{"role": "user", "content": "x"}])
    row = telemetry.records[0]
    assert "provider_usage" not in row
    assert "returned_model" not in row
    summary = telemetry.summary_since(0)
    assert summary["provider_reported_usage_available"] is False
    assert summary["returned_model_ids"] == []


def test_provider_telemetry_records_failed_calls_and_reraises():
    telemetry = ProviderTelemetry(FakeAdapter(fail=True))
    telemetry.set_context(task_id="task-3", condition="raw_model", stage="setup")
    with pytest.raises(RuntimeError, match="provider unavailable"):
        telemetry([{"role": "user", "content": "x"}])
    assert len(telemetry.records) == 1
    assert telemetry.records[0]["provider_error"] == "RuntimeError"
    assert telemetry.records[0]["stage"] == "setup"
