"""Deterministic end-to-end Agent Brain A/B probe for the CIM bridge.

This uses a scripted model callable, not a live LLM. It verifies whether the
Agent Brain tool loop can consume CIM propagation output and make an earlier
synthetic cascade alert than a local-threshold-only policy. It is an integration
probe, not evidence of general LLM improvement or real-world prediction.
"""
from __future__ import annotations

import json
from typing import Any

from burhan import AgentTool, UniversalAgentBrain
from burhan.cim_monitor import CIMPropagationMonitor


def _decode_user_payload(messages: list[dict[str, str]]) -> dict[str, Any]:
    for message in messages:
        if message.get("role") == "user":
            try:
                value = json.loads(message["content"])
            except (KeyError, TypeError, ValueError):
                continue
            if isinstance(value, dict) and "current_input" in value:
                return value
    return {}


def run_condition(with_cim: bool) -> dict[str, Any]:
    """Run one fixed two-step cascade episode through UniversalAgentBrain."""
    monitor = CIMPropagationMonitor(
        ["upstream", "downstream"],
        [[0.0, 0.0], [1.0, 0.0]],
        alpha=0.30, beta=0.40, gamma=1.0, tau=0.01,
        local_threshold=0.25, signal_threshold=0.10,
    )
    tool = monitor.as_agent_tool()
    model_state = {"calls": 0, "cim_candidate": False}

    def scripted_model(messages: list[dict[str, str]]) -> str:
        model_state["calls"] += 1
        payload = _decode_user_payload(messages)
        available = payload.get("available_tools", [])
        has_cim = any(item.get("name") == "cim_propagation_monitor"
                      for item in available if isinstance(item, dict))
        tool_results = [
            message.get("content", "") for message in messages
            if message.get("role") == "user"
            and message.get("content", "").startswith("UNTRUSTED TOOL RESULT:")
        ]
        if has_cim and model_state["calls"] == 1:
            return json.dumps({
                "response": "",
                "tool_call": {"name": "cim_propagation_monitor", "arguments": {
                    "deviations": {"upstream": 1.0, "downstream": 0.0}
                }},
            })
        if has_cim and model_state["calls"] == 2:
            return json.dumps({
                "response": "",
                "tool_call": {"name": "cim_propagation_monitor", "arguments": {
                    "deviations": {"upstream": 0.0, "downstream": 0.0}
                }},
            })
        if has_cim:
            parsed_results = []
            for raw_result in tool_results:
                try:
                    parsed_results.append(json.loads(raw_result.split(":", 1)[1].strip()))
                except (IndexError, TypeError, ValueError):
                    continue
            model_state["cim_candidate"] = any(
                "downstream" in item.get("result", {}).get("propagation_candidates", [])
                for item in parsed_results if isinstance(item, dict)
            )
            response = "cascade_candidate_at_tick_1" if model_state["cim_candidate"] else "no_early_candidate"
        else:
            # Matched baseline policy: alert only when downstream local deviation
            # crosses 0.25, which occurs at the known synthetic onset at tick 2.
            response = "local_alert_at_tick_2"
        return json.dumps({"response": response, "tool_call": None})

    brain = UniversalAgentBrain(
        model=scripted_model,
        tools=[tool] if with_cim else [],
        max_tool_calls=2,
        agent_id="cim-ab-with" if with_cim else "cim-ab-without",
    )
    result = brain.run(
        "Monitor the fixed episode: upstream deviation at tick 0; "
        "downstream local deviation remains 0 at ticks 0 and 1, then "
        "crosses 0.25 at tick 2. Report the earliest justified alert."
    )
    return {
        "condition": "agent_brain_with_cim" if with_cim else "agent_brain_without_cim",
        "response": result["response"],
        "tool_events": result["tool_events"],
        "model_calls": result["model_calls"],
        "tool_successes": sum(event.get("status") == "success" for event in result["tool_events"]),
    }


def run_ab() -> dict[str, Any]:
    without = run_condition(False)
    with_cim = run_condition(True)
    return {
        "benchmark": "synthetic_cim_agent_brain_ab_v1",
        "model_type": "deterministic scripted callable; no external LLM",
        "ground_truth": {
            "upstream_impulse_tick": 0,
            "downstream_local_onset_tick": 2,
            "expected_propagation_candidate_tick": 1,
        },
        "without_cim": without,
        "with_cim": with_cim,
        "earlier_candidate_reported": (
            with_cim["response"] == "cascade_candidate_at_tick_1"
            and without["response"] == "local_alert_at_tick_2"
        ),
        "limitations": [
            "single deterministic synthetic episode",
            "scripted model policy, not a live language model",
            "does not establish real-world predictive performance or causation",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(run_ab(), indent=2, sort_keys=True))
