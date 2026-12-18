"""Rebuild the V4 long-paraphrased persistence case offline and trace both snapshots.

No provider adapter, API key, network request, or retrieval-policy mutation is used.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

from burhan import UniversalAgentBrain
from benchmarks.agent_brain_v4_core import generate_scenarios
from benchmarks.agent_brain_v4_live import DISTRACTORS
from benchmarks.agent_brain_v4_retrieval_diagnostic import diagnose_snapshot


def rebuild(output_dir: str, seed: int = 20261218) -> dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    scenario = next(
        item for item in generate_scenarios(seed)
        if item.query_type == "long_paraphrased"
        and item.dimension == "long_horizon_persistence"
    )
    storage = out / "agent-memory.json"
    before = out / "snapshot-before-reload.json"
    after = out / "snapshot-after-reload.json"
    model_calls = {"count": 0}

    def no_op_model(_messages):
        model_calls["count"] += 1
        return json.dumps({"response": "", "tool_call": None})

    # Reproduce the live runner's setup + two unrelated turns, but keep the
    # model local and deterministic. Agent Brain persists user turns itself.
    brain = UniversalAgentBrain(
        no_op_model,
        persistence_path=str(storage),
        agent_id="v4-benchmark-agent",
        max_tool_calls=2,
    )
    for prompt in scenario.setup_prompts:
        brain.run(prompt)
    if scenario.setup_prompts:
        for prompt in DISTRACTORS:
            brain.run(prompt)

    if not storage.is_file():
        raise AssertionError("memory snapshot was not written after setup")
    shutil.copy2(storage, before)

    # Constructing a fresh instance forces deserialization from the persisted
    # snapshot, matching the live runner's restart boundary.
    reloaded = UniversalAgentBrain(
        no_op_model,
        persistence_path=str(storage),
        agent_id="v4-benchmark-agent",
        max_tool_calls=2,
    )
    if not reloaded.memory.knowledge_nodes and not reloaded.memory.episodic_memory:
        raise AssertionError("reloaded memory is unexpectedly empty")
    shutil.copy2(storage, after)

    before_report = diagnose_snapshot(
        str(before), scenario.prompt, recall_limit=5,
        expected_value=scenario.expected_answer,
    )
    after_report = diagnose_snapshot(
        str(after), scenario.prompt, recall_limit=5,
        expected_value=scenario.expected_answer,
    )
    report = {
        "qualification": "offline_reconstruction_not_original_live_snapshot",
        "provider_calls": 0,
        "local_noop_model_calls": model_calls["count"],
        "seed": seed,
        "scenario_id": scenario.scenario_id,
        "query_type": scenario.query_type,
        "setup_prompts": list(scenario.setup_prompts),
        "distractor_prompts": list(DISTRACTORS) if scenario.setup_prompts else [],
        "query": scenario.prompt,
        "expected_value": scenario.expected_answer,
        "storage_path": storage.name,
        "before_reload": before_report,
        "after_reload": after_report,
        "reload_snapshot_byte_identical": before.read_bytes() == after.read_bytes(),
        "interpretation": {
            "storage": (
                "present" if after_report.get("storage_exists")
                and after_report.get("expected_value_present_on_disk")
                else "missing_or_expected_value_absent"
            ),
            "retrieval": (
                "candidate_found" if after_report.get("candidate_top_k")
                else "no_candidates_scored"
            ),
            "retrieval_gate": after_report.get("candidate_top_k", []),
            "answerability_gate": after_report.get("answerability_gate"),
        },
    }
    report_path = out / "long-paraphrased-retrieval-diagnostic.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="agent-brain-v4-rebuild-diagnostic")
    parser.add_argument("--seed", type=int, default=20261218)
    args = parser.parse_args()
    report = rebuild(args.output_dir, args.seed)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
