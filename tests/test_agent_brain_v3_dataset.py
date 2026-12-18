import json
from pathlib import Path


def test_agent_brain_v3_task_set_is_frozen_and_balanced():
    path = Path(__file__).parents[1] / "benchmarks" / "agent_brain_v3_tasks.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    assert len(tasks) == 30
    assert len({task["id"] for task in tasks}) == 30
    counts = {
        category: sum(task["category"] == category for task in tasks)
        for category in ("persistent_memory", "tool_use", "reasoning")
    }
    assert counts == {
        "persistent_memory": 10,
        "tool_use": 10,
        "reasoning": 10,
    }
    assert all(task.get("expected") for task in tasks)
    assert all(
        task.get("write_prompt") and task.get("query_prompt")
        for task in tasks if task["category"] == "persistent_memory"
    )
    assert all(
        task.get("tool", {}).get("name") == "lookup_status"
        and task.get("prompt")
        and json.dumps(task["tool"].get("arguments", {}), sort_keys=True, separators=(",", ":")) in task["tool"].get("description", "")
        for task in tasks if task["category"] == "tool_use"
    )
    assert all(
        task.get("prompt") and task.get("expected")
        for task in tasks if task["category"] == "reasoning"
    )


def test_v3_adapter_retries_one_empty_completion_for_both_conditions():
    from benchmarks.agent_brain_v3_live import RetryEmptyResponseAdapter

    class FakeAdapter:
        model = "test-model"
        response_history = []

        def __init__(self):
            self.calls = 0

        def __call__(self, messages):
            self.calls += 1
            if self.calls == 1:
                raise ValueError("Model response has neither text content nor a tool call")
            return '{"response":"ok","tool_call":null}'

    fake = FakeAdapter()
    wrapped = RetryEmptyResponseAdapter(fake)
    assert wrapped([{"role": "user", "content": "test"}]) == '{"response":"ok","tool_call":null}'
    assert fake.calls == 2
    assert wrapped.model == "test-model"


def test_v3_adapter_does_not_retry_unrelated_or_persistent_errors():
    from benchmarks.agent_brain_v3_live import RetryEmptyResponseAdapter

    class FakeAdapter:
        def __init__(self, error):
            self.error = error
            self.calls = 0

        def __call__(self, messages):
            self.calls += 1
            raise self.error

    unrelated = FakeAdapter(ValueError("invalid schema"))
    try:
        RetryEmptyResponseAdapter(unrelated)([])
        assert False, "expected unrelated error"
    except ValueError as exc:
        assert str(exc) == "invalid schema"
    assert unrelated.calls == 1

    persistent = FakeAdapter(ValueError("Model response has neither text content nor a tool call"))
    try:
        RetryEmptyResponseAdapter(persistent)([])
        assert False, "expected persistent empty-response error"
    except ValueError as exc:
        assert "neither text content" in str(exc)
    assert persistent.calls == 2
