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
        for task in tasks if task["category"] == "tool_use"
    )
    assert all(
        task.get("prompt") and task.get("expected")
        for task in tasks if task["category"] == "reasoning"
    )
