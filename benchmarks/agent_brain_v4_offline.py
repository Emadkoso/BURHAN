"""Offline V4 harness: export prompts or score a completed response file.

No provider SDK is imported and no network/API call is made by this script.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from agent_brain_v4_core import (
    build_report,
    generate_scenarios,
    prompt_payload,
    score_scenario,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261218)
    parser.add_argument("--export-prompts", help="Write model-visible JSONL prompts (no answer key)")
    parser.add_argument("--responses", help="Score JSONL rows: scenario_id, answer, optional tool_events")
    parser.add_argument("--output", default="agent-brain-v4-offline-report.json")
    args = parser.parse_args()
    if bool(args.export_prompts) == bool(args.responses):
        parser.error("choose exactly one of --export-prompts or --responses")

    scenarios = generate_scenarios(args.seed)
    if args.export_prompts:
        payloads = [prompt_payload(item) for item in scenarios]
        encoded = "".join(json.dumps(row, ensure_ascii=False) + "\\n" for row in payloads)
        Path(args.export_prompts).write_text(encoded, encoding="utf-8")
        print(json.dumps({
            "exported": len(payloads),
            "seed": args.seed,
            "prompt_file_sha256": hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
            "answer_key_in_export": False,
            "provider_calls": 0,
        }, indent=2))
        return 0

    by_id = {item.scenario_id: item for item in scenarios}
    responses: dict[str, dict[str, Any]] = {}
    for line_number, line in enumerate(Path(args.responses).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        item = json.loads(line)
        scenario_id = item.get("scenario_id")
        if scenario_id not in by_id:
            raise SystemExit(f"unknown scenario_id on line {line_number}: {scenario_id!r}")
        if scenario_id in responses:
            raise SystemExit(f"duplicate scenario_id: {scenario_id}")
        responses[scenario_id] = item

    scored = []
    for scenario in scenarios:
        response = responses.get(scenario.scenario_id)
        if response is None:
            scored.append({
                "scenario_id": scenario.scenario_id,
                "dimension": scenario.dimension,
                "success": False,
                "critical_failure": False,
                "reasons": ["missing_response"],
            })
        else:
            scored.append(score_scenario(scenario, response))

    report = build_report(args.seed, scored)
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "scored_rows": len(scored),
        "received_responses": len(responses),
        "missing_responses": len(scenarios) - len(responses),
        "provider_calls": 0,
        "report": args.output,
        "qualification": report["qualification"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
