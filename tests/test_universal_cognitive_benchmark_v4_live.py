import json
import pytest

from benchmarks.universal_cognitive_benchmark_v4 import generate_tasks
from benchmarks.universal_cognitive_benchmark_v4_live import (
    GuardedProvider, UniversalV4LiveExecutor,
)

class FakeProvider:
    def __init__(self):
        self.calls = 0
    def __call__(self, messages):
        self.calls += 1
        return json.dumps({"response": "fixture-response", "tool_call": None})

def test_guarded_provider_blocks_before_request_and_token_overrun():
    fake = FakeProvider()
    guarded = GuardedProvider(fake, max_requests=1, max_tokens=1000, max_output_tokens=32)
    guarded([{"role": "user", "content": "hello"}])
    assert guarded.requests == fake.calls == 1
    with pytest.raises(RuntimeError, match="request budget"):
        guarded([{"role": "user", "content": "second"}])
    assert fake.calls == 1

    fake2 = FakeProvider()
    guarded2 = GuardedProvider(fake2, max_requests=5, max_tokens=1, max_output_tokens=32)
    with pytest.raises(RuntimeError, match="token reservation"):
        guarded2([{"role": "user", "content": "hello"}])
    assert fake2.calls == 0

def test_live_executor_uses_shared_three_condition_contract_without_network():
    fake = FakeProvider()
    guarded = GuardedProvider(fake, max_requests=20, max_tokens=10000, max_output_tokens=32)
    tasks = generate_tasks(seed=3, per_dimension=1)
    executor = UniversalV4LiveExecutor(guarded, "/tmp/universal-v4-live-test")
    task = tasks[0]
    raw = executor.execute(task, "raw_model", 4)
    neutral = executor.execute(task, "raw_model_with_neutral_memory_control", 4)
    assert raw.answer == neutral.answer == "fixture-response"
    assert fake.calls == guarded.requests
    assert guarded.requests > 0
