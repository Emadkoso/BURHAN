import json

from benchmarks.universal_cognitive_benchmark_v4 import Execution, generate_tasks
from benchmarks.universal_cognitive_benchmark_v4_instrumented_live import TrialTelemetryExecutor
from benchmarks.universal_v4_telemetry import ProviderTelemetry


class FakeProvider:
    def __init__(self):
        self.calls = 0
        self.response_history = []

    def __call__(self, messages):
        self.calls += 1
        self.response_history.append({
            "model": "returned-fixture-model",
            "usage": {"prompt_tokens": 7, "completion_tokens": 2},
        })
        return json.dumps({"response": "ok", "tool_call": None})


class FakeExecutor:
    live_provider_calls = 1

    def __init__(self, telemetry):
        self.telemetry = telemetry

    def execute(self, task, condition, seed):
        self.telemetry([{"role": "user", "content": "synthetic prompt"}])
        return Execution(answer="ok")


def test_trial_executor_attaches_all_calls_and_context_to_execution_metadata():
    provider = FakeProvider()
    telemetry = ProviderTelemetry(provider, requested_model="requested-fixture-model")
    executor = TrialTelemetryExecutor(FakeExecutor(telemetry), telemetry)
    task = generate_tasks(seed=2, per_dimension=1)[0]
    result = executor.execute(task, "raw_model", 9)
    details = result.metadata["provider_telemetry"]
    assert details["summary"]["provider_calls"] == 1
    assert len(details["calls"]) == 1
    call = details["calls"][0]
    assert call["task_id"] == task.task_id
    assert call["family_id"] == task.family_id
    assert call["condition"] == "raw_model"
    assert call["execution_seed"] == 9
    assert call["stage"] == "trial_execution_unclassified"
    assert call["returned_model"] == "returned-fixture-model"
    assert call["provider_usage"]["prompt_tokens"] == 7


def test_trial_executor_preserves_telemetry_when_execution_raises():
    provider = FakeProvider()
    telemetry = ProviderTelemetry(provider)

    class FailingExecutor:
        live_provider_calls = 1

        def execute(self, task, condition, seed):
            telemetry([{"role": "user", "content": "request before failure"}])
            raise RuntimeError("synthetic failure")

    executor = TrialTelemetryExecutor(FailingExecutor(), telemetry)
    task = generate_tasks(seed=4, per_dimension=1)[0]
    result = executor.execute(task, "burhan_assisted", 10)
    assert result.valid_model_attempt is False
    assert "synthetic failure" in result.operational_error
    assert result.metadata["provider_telemetry"]["summary"]["provider_calls"] == 1
