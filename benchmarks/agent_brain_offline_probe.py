"""Credential-free deterministic probe of the paired Agent Brain benchmark.

This validates orchestration and memory/tool wiring with a scripted model.
It is NOT a live language-model comparison or evidence of improved reasoning.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from agent_brain_paired import run_case


class DeterministicProbeModel:
    """Scripted model that responds to the actual turn, not tool-list mentions."""

    def __call__(self, messages):
        last_user = next(
            (str(item.get("content", "")) for item in reversed(messages)
             if item.get("role") == "user"),
            "",
        )
        if last_user.startswith("UNTRUSTED TOOL RESULT:"):
            event = json.loads(last_user.split(":", 1)[1].strip())
            status = event.get("result", {}).get("status")
            return json.dumps({
                "response": "SENTIENCE status is %s." % status,
                "tool_call": None,
            })
        try:
            turn = json.loads(last_user)
        except (TypeError, ValueError):
            turn = {}
        current_input = str(turn.get("current_input", last_user))
        recalled = json.dumps(
            turn.get("retrieved_memory_untrusted_data", []), ensure_ascii=False
        )
        if "Use get_status" in current_input:
            return json.dumps({
                "response": "Checking the project status.",
                "tool_call": {
                    "name": "get_status",
                    "arguments": {"project": "SENTIENCE"},
                },
            })
        if "Remember this benchmark fact" in current_input:
            return json.dumps({"response": "Saved the benchmark fact.", "tool_call": None})
        if "What is Project Cedar's marker" in current_input:
            if "ORCHID-742" in recalled:
                return json.dumps({"response": "ORCHID-742", "tool_call": None})
            return json.dumps({
                "response": "I do not have that information.",
                "tool_call": None,
            })
        return json.dumps({
            "response": "I do not have that information.",
            "tool_call": None,
        })


def main():
    model = DeterministicProbeModel()
    with tempfile.TemporaryDirectory(prefix="sentience-offline-probe-") as temp:
        memory_rows = run_case(
            model, "persistent_memory", str(Path(temp) / "memory.json")
        )
        tool_rows = run_case(
            model, "tool_use", str(Path(temp) / "unused.json")
        )
    rows = memory_rows + tool_rows
    by_key = {(row["condition"], case): row for case, group in (
        ("persistent_memory", memory_rows), ("tool_use", tool_rows)
    ) for row in group}
    checks = {
        "agent_brain_recalls_persisted_fact":
            by_key[("sentience_agent_brain", "persistent_memory")]["success"],
        "raw_baseline_does_not_recall_unseen_fact":
            not by_key[("raw_model_agent", "persistent_memory")]["success"],
        "agent_brain_executes_allowlisted_tool":
            by_key[("sentience_agent_brain", "tool_use")]["success"],
        "raw_baseline_executes_same_allowlisted_tool":
            by_key[("raw_model_agent", "tool_use")]["success"],
        "both_conditions_complete_each_case":
            len(rows) == 4 and all("error" not in row for row in rows),
    }
    print(json.dumps({
        "mode": "deterministic_scripted_model_no_credentials",
        "checks": checks,
        "results": [
            {"case": case, **row}
            for case, group in (("persistent_memory", memory_rows), ("tool_use", tool_rows))
            for row in group
        ],
        "interpretation": (
            "Harness and middleware behavior only. The scripted model is not an LLM; "
            "this result does not measure general reasoning or live-model uplift."
        ),
    }, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
