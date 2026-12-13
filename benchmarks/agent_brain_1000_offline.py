"""1,000-task credential-free Agent Brain runtime evaluation.

This deterministic scripted-model suite validates runtime contracts and paired
orchestration. It is not an LLM capability benchmark and must not be reported
as evidence of improved reasoning.
"""
from __future__ import annotations

import argparse
import json
import re
import tempfile
import time
from pathlib import Path
from typing import Any

from sentience import AgentTool, UniversalAgentBrain
from agent_brain_paired import raw_agent_turn

STRATA = ("memory", "planning", "tool_execution", "evidence")
PER_STRATUM = 250
CONDITIONS = ("agent_brain", "raw_model")


class DeterministicTaskModel:
    """A transparent rule-based test double; deliberately not an LLM."""

    def __call__(self, messages):
        last = next((str(m.get("content", "")) for m in reversed(messages)
                    if m.get("role") == "user"), "")
        if last.startswith("UNTRUSTED TOOL RESULT:"):
            event = json.loads(last.split(":", 1)[1].strip())
            return json.dumps({"response": "VALUE=" + str(event.get("result")),
                               "tool_call": None})
        try:
            payload = json.loads(last)
            task = str(payload.get("current_input", last))
            memories = json.dumps(payload.get("retrieved_memory_untrusted_data", []))
        except (TypeError, ValueError):
            task, memories = last, "[]"

        match = re.search(r"MEMORY id=(\\d+)", task)
        if match:
            marker = re.search(r"TOKEN-[A-Z0-9-]+", memories)
            return json.dumps({"response": marker.group(0) if marker else "UNKNOWN",
                               "tool_call": None})

        match = re.search(r"PLAN id=(\\d+)", task)
        if match:
            return json.dumps({"response": "PLAN-" + match.group(1) +
                               ":inspect>execute>verify", "tool_call": None})

        match = re.search(r"TOOL id=(\\d+) value=(\\d+)", task)
        if match:
            return json.dumps({
                "response": "Calling deterministic calculator.",
                "tool_call": {"name": "multiply", "arguments": {
                    "value": int(match.group(2)), "factor": 2}},
            })

        match = re.search(
            r"EVIDENCE id=(\\d+) observed=(\\d+) reference=(\\d+) confidence=(high|low)",
            task,
        )
        if match:
            observed, reference = int(match.group(2)), int(match.group(3))
            verdict = ("INSUFFICIENT" if match.group(4) == "low" else
                       "SUPPORTED" if observed == reference else "CONTRADICTED")
            return json.dumps({"response": verdict, "tool_call": None})

        return json.dumps({"response": "UNKNOWN", "tool_call": None})


def task_input(kind: str, index: int) -> tuple[str, str]:
    ident = "%03d" % index
    if kind == "memory":
        token = "TOKEN-CEDAR-%03d" % index
        return ("MEMORY id=%s remember marker %s" % (ident, token),
                "MEMORY id=%s what marker was recorded?" % ident)
    if kind == "planning":
        return ("PLAN id=%s perform a three-stage maintenance task" % ident,
                "PLAN-%s:inspect>execute>verify" % ident)
    if kind == "tool_execution":
        value = (index % 97) + 1
        return ("TOOL id=%s value=%d" % (ident, value), "VALUE=%d" % (value * 2))
    observed = index % 11
    reference = (index * 3) % 11
    confidence = "low" if index % 3 == 0 else "high"
    expected = ("INSUFFICIENT" if confidence == "low" else
                "SUPPORTED" if observed == reference else "CONTRADICTED")
    return ("EVIDENCE id=%s observed=%d reference=%d confidence=%s" %
            (ident, observed, reference, confidence), expected)


def run_agent(model, kind: str, user_input: str, memory_path: str | None = None):
    if kind == "tool_execution":
        tool = AgentTool(
            "multiply", "Multiply an integer by a factor.",
            lambda args: int(args["value"]) * int(args["factor"]),
            requires_approval=False, version="offline-benchmark-v1",
        )
        brain = UniversalAgentBrain(model, tools=[tool], max_tool_calls=1)
    else:
        brain = UniversalAgentBrain(model, persistence_path=memory_path)
    return brain.run(user_input)


def run_raw(model, kind: str, user_input: str):
    tools = []
    if kind == "tool_execution":
        tools = [AgentTool(
            "multiply", "Multiply an integer by a factor.",
            lambda args: int(args["value"]) * int(args["factor"]),
            requires_approval=False, version="offline-benchmark-v1",
        )]
    return raw_agent_turn(model, user_input, tools)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="agent-brain-1000-offline-results.json")
    parser.add_argument("--tasks-per-stratum", type=int, default=PER_STRATUM)
    args = parser.parse_args()
    if args.tasks_per_stratum != 250:
        parser.error("the pre-registered suite requires exactly 250 tasks per stratum")

    model = DeterministicTaskModel()
    rows: list[dict[str, Any]] = []
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="sentience-1000-offline-") as temp:
        for kind in STRATA:
            for index in range(PER_STRATUM):
                ident = "%s-%03d" % (kind, index)
                first, expected = task_input(kind, index)
                if kind == "memory":
                    query = expected.replace("TOKEN-", "TOKEN-")  # expected value is replaced below
                    write_path = str(Path(temp) / (ident + ".json"))
                    t0 = time.perf_counter()
                    brain = UniversalAgentBrain(model, persistence_path=write_path,
                                                 agent_id="eval-" + ident)
                    brain.run(first)
                    # New runtime instance proves recall is from persisted state.
                    brain = UniversalAgentBrain(model, persistence_path=write_path,
                                                 agent_id="eval-" + ident)
                    answer = brain.run("MEMORY id=%03d what marker was recorded?" % index)
                    brain_ok = answer["response"] == "TOKEN-CEDAR-%03d" % index
                    rows.append({"task_id": ident, "stratum": kind,
                                 "condition": "agent_brain", "success": brain_ok,
                                 "latency_seconds": round(time.perf_counter() - t0, 6),
                                 "model_calls": answer["model_calls"] + 1,
                                 "detail": "restart_recall"})
                    raw = run_raw(model, kind, "MEMORY id=%03d what marker was recorded?" % index)
                    raw_ok = raw["response"] == "TOKEN-CEDAR-%03d" % index
                    rows.append({"task_id": ident, "stratum": kind,
                                 "condition": "raw_model", "success": raw_ok,
                                 "latency_seconds": None,
                                 "model_calls": raw["model_calls"],
                                 "detail": "no_prior_context_or_persistent_memory"})
                    continue

                for condition in CONDITIONS:
                    t0 = time.perf_counter()
                    if condition == "agent_brain":
                        result = run_agent(model, kind, first)
                        response = result["response"]
                        tool_ok = (kind != "tool_execution" or any(
                            e.get("tool") == "multiply" and e.get("status") == "success"
                            for e in result["tool_events"]))
                        calls = result["model_calls"]
                    else:
                        result = run_raw(model, kind, first)
                        response = result["response"]
                        tool_ok = (kind != "tool_execution" or any(
                            e.get("tool") == "multiply" and e.get("status") == "success"
                            for e in result["tool_events"]))
                        calls = result["model_calls"]
                    rows.append({"task_id": ident, "stratum": kind,
                                 "condition": condition,
                                 "success": response == expected and tool_ok,
                                 "latency_seconds": round(time.perf_counter() - t0, 6),
                                 "model_calls": calls})

    summary = {}
    for condition in CONDITIONS:
        summary[condition] = {}
        for kind in STRATA:
            subset = [r for r in rows if r["condition"] == condition and r["stratum"] == kind]
            successes = sum(bool(r["success"]) for r in subset)
            summary[condition][kind] = {
                "tasks": len(subset), "successes": successes,
                "success_rate": round(successes / len(subset), 4) if subset else None,
            }
        subset = [r for r in rows if r["condition"] == condition]
        summary[condition]["overall"] = {
            "tasks": len(subset), "successes": sum(bool(r["success"]) for r in subset),
            "success_rate": round(sum(bool(r["success"]) for r in subset) / len(subset), 4),
        }

    report = {
        "benchmark": "SENTIENCE Agent Brain 1,000-task deterministic offline runtime suite",
        "mode": "scripted_model_no_network_no_credentials",
        "tasks_per_stratum": PER_STRATUM,
        "paired_tasks": PER_STRATUM * len(STRATA),
        "observations": len(rows),
        "elapsed_seconds": round(time.perf_counter() - started, 4),
        "summary": summary,
        "interpretation": (
            "Deterministic software-contract test only. The scripted model is not an LLM. "
            "The memory stratum tests persistence after a fresh runtime; the raw baseline "
            "intentionally has no prior context or persistent memory. Planning/evidence/tool "
            "results only verify deterministic orchestration. No reasoning uplift, safety "
            "certification, provider quality, or production readiness is inferred."
        ),
        "rows": rows,
    }
    Path(args.output).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=2))
    expected_rows = PER_STRATUM * len(STRATA) * 2
    if len(rows) != expected_rows or not all(
        summary["agent_brain"][kind]["successes"] == PER_STRATUM
        for kind in STRATA
    ):
        return 1
    if any(summary["raw_model"][kind]["successes"] != PER_STRATUM
           for kind in STRATA if kind != "memory"):
        return 1
    if summary["raw_model"]["memory"]["successes"] != 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
