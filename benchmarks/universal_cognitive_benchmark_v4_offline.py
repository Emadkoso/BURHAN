"""Offline interface for the shared Universal V4 core.

Exports the same task/condition plan consumed by a live adapter and scores
collected responses with the shared scorer. It never calls a provider.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from universal_cognitive_benchmark_v4 import (
    CONDITIONS, Execution, generate_tasks, run_suite,
)

class ResponseFileExecutor:
    evidence_class = "offline_response_file_scoring_not_live_model_evidence"
    live_provider_calls = 0

    def __init__(self, responses: dict[tuple[str, str], dict[str, Any]]) -> None:
        self.responses = responses

    def execute(self, task, condition, seed):
        item = self.responses[(task.task_id, condition)]
        return Execution(
            answer=str(item.get("answer", "")),
            tool_events=tuple(item.get("tool_events", [])),
            valid_model_attempt=bool(item.get("valid_model_attempt", True)),
            operational_error=item.get("operational_error"),
            metadata={**item.get("metadata", {}), "source": "offline_response_file"},
        )

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261218)
    parser.add_argument("--per-dimension", type=int, default=25)
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--export-prompts", help="Export model-visible prompts for all conditions")
    parser.add_argument("--responses", help="JSONL: task_id, condition, answer, optional tool_events")
    parser.add_argument("--output", default="universal-v4-offline-report.json")
    args = parser.parse_args()
    if bool(args.export_prompts) == bool(args.responses):
        parser.error("choose exactly one of --export-prompts or --responses")

    tasks = generate_tasks(args.seed, args.per_dimension)
    if args.export_prompts:
        rows = []
        for task in tasks:
            for condition in CONDITIONS:
                rows.append({
                    "task_id": task.task_id,
                    "family_id": task.family_id,
                    "dimension": task.dimension,
                    "condition": condition,
                    "setup": list(task.setup),
                    "prompt": task.prompt,
                    "required_tool_descriptions": [
                        event["tool"] for event in task.required_tool_events
                    ],
                    "protocol": (
                        {
                            "feedback_event": {
                                key: task.evaluator_metadata["feedback"][key]
                                for key in ("domain", "failed_action", "recommended_action", "evidence", "outcome", "context")
                            },
                            "near_transfer_prompt": task.evaluator_metadata["near_transfer_prompt"],
                            "far_transfer_prompt": task.evaluator_metadata["far_transfer_prompt"],
                        }
                        if task.dimension == "feedback_transfer_adaptation" else
                        {
                            "goal_protocol": task.evaluator_metadata["goal_protocol"],
                        }
                        if task.dimension == "long_horizon_goal_continuity" else {}
                    ),
                })
        Path(args.export_prompts).write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
        print(json.dumps({
            "tasks": len(tasks), "conditions": len(CONDITIONS),
            "exported_condition_prompts": len(rows), "provider_calls": 0,
            "answer_keys_exported": False,
        }, indent=2))
        return 0

    responses: dict[tuple[str, str], dict[str, Any]] = {}
    for line_no, line in enumerate(Path(args.responses).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        item = json.loads(line)
        key = (str(item.get("task_id", "")), str(item.get("condition", "")))
        if key[1] not in CONDITIONS:
            raise SystemExit(f"unknown condition on line {line_no}: {key[1]!r}")
        if key in responses:
            raise SystemExit(f"duplicate response on line {line_no}: {key}")
        responses[key] = item

    report = run_suite(
        ResponseFileExecutor(responses), tasks, args.seed, args.repetitions
    )
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "scheduled_executions": report["scheduled_executions"],
        "scored_rows": len(report["rows"]),
        "provider_calls": 0,
        "evidence_class": report["evidence_class"],
        "report": args.output,
    }, indent=2))
    return 1 if any(row.get("operational_error") for row in report["rows"]) else 0

if __name__ == "__main__":
    raise SystemExit(main())
