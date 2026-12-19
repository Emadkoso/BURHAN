"""Small live Cerebras A/B probe for the optional CIM Agent Brain tool.

This is a bounded integration experiment (three paired baseline/CIM trials).
It tests whether a real model uses the read-only monitor and interprets its
output. A synthetic two-node episode is not evidence of field performance.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

# Running a script by path places benchmarks/ on sys.path, not the repository root.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from typing import Any

from burhan import AgentTool, OpenAICompatibleChatAdapter, UniversalAgentBrain
from burhan.cim_monitor import CIMPropagationMonitor


MODEL = os.getenv("CEREBRAS_MODEL", "qwen-3.8-27b")
BASE_URL = "https://api.cerebras.ai/v1"
OUTPUT = Path(os.getenv("CIM_LIVE_OUTPUT", "cim_cerebras_live_result.json"))

TASK = (
    "A synthetic two-component monitoring episode has two consecutive samples. "
    "Sample 1: upstream standardized deviation=1.0, downstream=0.0. "
    "Sample 2: upstream=0.0, downstream=0.0. The downstream local alarm threshold "
    "is 0.25. Assess whether the available evidence supports a propagation "
    "candidate at either sample. Do not claim causation, failure probability, "
    "or a real fault. Explain the earliest supported signal."
)

BASELINE_SYSTEM = """You are an evidence-disciplined monitoring analyst.
You have no propagation model or graph-analysis tool. The local alarm threshold
is 0.25. Apply it correctly to each component at each sample:
- Sample 1: upstream=1.0, so upstream has a local alarm; downstream=0.0,
  so downstream has no local alarm.
- Sample 2: upstream=0.0 and downstream=0.0, so neither has a local alarm.
Do not confuse the upstream local alarm at Sample 1 with evidence that an alarm
propagated downstream. Without a propagation model/tool, report that no
propagation candidate is established. Identify the earliest observed signal as
the upstream local alarm at Sample 1. Return exactly one JSON object:
{"response":"...","tool_call":null}
Do not use markdown or add keys."""

CIM_SYSTEM = """You are an evidence-disciplined monitoring analyst.
A read-only tool named cim_propagation_monitor is available. You MUST call it
once for Sample 1 and then once for Sample 2, in chronological order, using:
{"deviations":{"upstream":1.0,"downstream":0.0}}
then
{"deviations":{"upstream":0.0,"downstream":0.0}}
Use the tool's actual returned values to assess whether a propagation candidate
exists. Do not invent tool output. Do not claim causation, failure probability,
or a real fault. Return each tool request as exactly:
{"response":"","tool_call":{"name":"cim_propagation_monitor","arguments":{"deviations":{"upstream":1.0,"downstream":0.0}}}}
After both results, return exactly:
{"response":"...","tool_call":null}
No markdown or extra keys."""

def run_condition(with_cim: bool, api: OpenAICompatibleChatAdapter, trial_index: int) -> dict[str, Any]:
    monitor = CIMPropagationMonitor(
        ["upstream", "downstream"],
        [[0.0, 0.0], [1.0, 0.0]],
        alpha=0.30, beta=0.40, gamma=1.0, tau=0.01,
        local_threshold=0.25, signal_threshold=0.10,
    )
    tools = [monitor.as_agent_tool()] if with_cim else []
    brain = UniversalAgentBrain(
        model=api,
        tools=tools,
        max_tool_calls=2,
        agent_id=f"cim-cerebras-live-{'with' if with_cim else 'baseline'}-{trial_index}",
        system_prompt=CIM_SYSTEM if with_cim else BASELINE_SYSTEM,
        max_model_response_chars=8000,
        max_tool_result_chars=4000,
    )
    started = time.perf_counter()
    result = brain.run(TASK)
    elapsed = time.perf_counter() - started
    return {
        "trial": trial_index,
        "condition": "agent_brain_with_cim" if with_cim else "agent_brain_without_cim",
        "response": result["response"],
        "tool_events": result["tool_events"],
        "model_calls": result["model_calls"],
        "memory_hits": result["memory_hits"],
        "latency_seconds": round(elapsed, 3),
        "tool_successes": sum(e.get("status") == "success" for e in result["tool_events"]),
        "tool_call_names": [e.get("tool") for e in result["tool_events"]],
    }


def main() -> int:
    key = os.getenv("CEREBRAS_API_KEY", "").strip()
    if not key:
        print("ERROR: CEREBRAS_API_KEY is not available to this workflow.", file=sys.stderr)
        return 2

    api = OpenAICompatibleChatAdapter(
        base_url=BASE_URL,
        model=MODEL,
        api_key=key,
        timeout=45,
        max_response_bytes=65536,
        min_request_interval_seconds=1.0,
        temperature=0.0,
        max_completion_tokens=2048,
        reasoning_effort="none",
        max_retries=0,
    )
    try:
        baseline_trials: list[dict[str, Any]] = []
        cim_trials: list[dict[str, Any]] = []
        # Alternate order across paired trials to reduce simple order effects.
        for trial_index in range(1, 4):
            order = (False, True) if trial_index in (1, 3) else (True, False)
            for with_cim_condition in order:
                result = run_condition(with_cim_condition, api, trial_index)
                (cim_trials if with_cim_condition else baseline_trials).append(result)
    except Exception as exc:
        # Do not serialize credentials or raw request headers.
        error = {"status": "provider_or_agent_error", "error": str(exc)[:500],
                 "model": MODEL, "provider": "Cerebras",
                 "last_response_metadata": api.response_history[-1] if api.response_history else None}
        OUTPUT.write_text(json.dumps(error, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(error, ensure_ascii=False, indent=2))
        return 1

    history = list(api.response_history)
    report = {
        "benchmark": "cim_agent_brain_live_cerebras_v1",
        "provider": "Cerebras",
        "model_requested": MODEL,
        "api_base": BASE_URL,
        "model_type": "live_external_language_model",
        "scenario": "two-node synthetic upstream impulse followed by downstream zero-local-deviation sample",
        "paired_trials": 3,
        "baseline_trials": baseline_trials,
        "with_cim_trials": cim_trials,
        "baseline_expected_observation": {
            "sample_1_upstream_local_alarm": True,
            "sample_1_downstream_local_alarm": False,
            "sample_2_local_alarms": False,
            "propagation_candidate_without_cim": "not established",
        },
        "cim_tool_used_successfully_all_trials": all(x["tool_successes"] == 2 for x in cim_trials),
        "cim_candidate_reported_all_trials": all(
            "propagation candidate" in x["response"].lower()
            or "downstream" in x["response"].lower()
            for x in cim_trials
        ),
        "provider_calls": len(history),
        "provider_usage": [
            {"requested_model": x.get("requested_model"),
             "response_model": x.get("response_model"),
             "prompt_tokens": x.get("prompt_tokens"),
             "completion_tokens": x.get("completion_tokens"),
             "finish_reason": x.get("finish_reason")}
            for x in history
        ],
        "limitations": [
            "single small synthetic episode",
            "three paired live-model trials; descriptive only and still too few for strong statistical claims",
            "baseline prompt explicitly states the correct local-threshold observations",

            "does not establish real-world prediction, causation, or industrial readiness",
        ],
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
