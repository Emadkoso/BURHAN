"""Matched, offline cognitive-cycle benchmark across Agent, NPC and robotics.

No network, credentials, paid APIs, hardware, or stochastic model calls are used.
The host verifier is deterministic and explicitly scoped to this test harness.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List

from burhan import NPCBrain, UniversalAgentBrain, UniversalEmbodiedAdapter
from burhan.kae_evidence_kernel import EpistemicState, Polarity
from burhan.types import WorldObservation


TASK = {
    "task": "route_clear",
    "position": [0, 0],
    "target": [1, 0],
    "observation": "The next corridor segment is clear.",
}
MODEL_OUTPUT = json.dumps({"response": "Recorded for the test.", "tool_call": None})


def _latest_decision_record(cycle: Any) -> Dict[str, Any]:
    for event in reversed(cycle._state()["events"]):
        if event.get("event_type") == "decision":
            payload = event.get("payload", {})
            if isinstance(payload.get("claim_id"), str) and isinstance(payload.get("decision_id"), str):
                return payload
    raise AssertionError("runtime did not journal a decision claim and identifier")


def _memory_size(runtime: Any, domain: str) -> int:
    memory = runtime.memory if domain in ("agent", "robot") else runtime.tii
    return len(json.dumps(memory.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8"))


def _median(values: List[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def _percentile95(values: List[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def run_suite(repeats: int = 30) -> Dict[str, Any]:
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise ValueError("repeats must be a positive integer")

    runtimes = {
        "agent": UniversalAgentBrain(
            lambda messages: MODEL_OUTPUT, agent_id="matched-agent"
        ),
        "npc": NPCBrain(ticks_per_game_day=86400, seed=17),
        "robot": UniversalEmbodiedAdapter("matched-ground-robot", instance_id="matched-ground-robot"),
    }
    results: Dict[str, Any] = {}

    for domain, runtime in runtimes.items():
        cycle = runtime.cognitive_cycle
        if domain == "npc":
            runtime.step(WorldObservation(
                step=0, position=(0, 0), energy=100.0, max_energy=100.0,
                active_goal=(1, 0), visible_cells=[],
            ))
        before_bytes = _memory_size(runtime, domain)
        native_decision_ids: List[str] = []
        latencies_ms: List[float] = []
        correct_unknown = 0
        correct_supported = 0
        correct_conflict = 0
        memory_stored = 0
        memory_withheld = 0

        for index in range(repeats):
            started = time.perf_counter_ns()
            if domain == "agent":
                runtime.run("Evaluate whether the next corridor segment is clear.")
            elif domain == "npc":
                runtime.step(WorldObservation(
                    step=index + 1, position=(0, 0), energy=100.0, max_energy=100.0,
                    active_goal=(1, 0), visible_cells=[],
                    last_action_event="moved" if index else "none",
                ))
            else:
                observation = runtime.observe(index, TASK)
                decision = runtime.decide({"action": "inspect", "target": [1, 0]})
                runtime.feedback(decision.decision_id, "accepted", "host accepted proposal")

            native_decision = _latest_decision_record(cycle)
            claim_id = native_decision["claim_id"]
            native_decision_ids.append(native_decision["decision_id"])
            initial = cycle.verify(claim_id)
            preflight = cycle.decide(
                "preflight-" + domain + "-" + str(index), claim_id,
                {"proposal": "inspect corridor"}, require_supported=True,
            )
            assert initial["state"] == EpistemicState.UNKNOWN.value
            assert preflight["status"] == "blocked_unknown"
            assert preflight["execution_authorized"] is False
            correct_unknown += 1

            cycle.evidence_kernel.record_evidence(
                "host-support-" + domain + "-" + str(index),
                claim_id,
                "deterministic-host-verifier",
                source_authenticated=True,
                content_verified=True,
            )
            supported = cycle.verify(claim_id)
            supported_decision = cycle.decide(
                "supported-" + domain + "-" + str(index), claim_id,
                {"proposal": "inspect corridor"}, require_supported=True,
            )
            assert supported["state"] == EpistemicState.SUPPORTED.value
            assert supported_decision["status"] == "advisory_ready"
            assert supported_decision["execution_authorized"] is False
            correct_supported += 1

            stored = cycle.remember_supported(
                claim_id, "matched-task-" + str(index), TASK
            )
            assert stored["status"] == "stored"
            assert cycle.get_memory("matched-task-" + str(index)) is not None
            memory_stored += 1

            cycle.evidence_kernel.record_evidence(
                "host-conflict-" + domain + "-" + str(index),
                claim_id,
                "independent-conflict-verifier",
                polarity=Polarity.REFUTE,
                source_authenticated=True,
                content_verified=True,
            )
            conflicted = cycle.verify(claim_id)
            assert conflicted["state"] == EpistemicState.CONFLICT.value
            assert cycle.get_memory("matched-task-" + str(index)) is None
            correct_conflict += 1
            memory_withheld += 1

            audit = cycle.audit()
            assert audit["cycle_ledger_valid"] is True
            assert audit["evidence"]["ledger_valid"] is True
            latencies_ms.append((time.perf_counter_ns() - started) / 1_000_000.0)

        if domain == "npc":
            runtime.step(WorldObservation(
                step=repeats + 1, position=(0, 0), energy=100.0, max_energy=100.0,
                active_goal=(1, 0), visible_cells=[], last_action_event="moved",
            ))
        feedback_ids = {
            event.get("payload", {}).get("decision_id")
            for event in cycle._state()["events"]
            if event.get("event_type") == "feedback"
        }
        assert set(native_decision_ids).issubset(feedback_ids)
        after_bytes = _memory_size(runtime, domain)
        results[domain] = {
            "cycles": repeats,
            "native_decisions_with_feedback": len(set(native_decision_ids) & feedback_ids),
            "latency_ms": {
                "median": round(_median(latencies_ms), 4),
                "p95": round(_percentile95(latencies_ms), 4),
                "min": round(min(latencies_ms), 4),
                "max": round(max(latencies_ms), 4),
            },
            "decision_accuracy": {
                "unknown_blocked": correct_unknown,
                "supported_advisory_ready": correct_supported,
                "conflict_preserved": correct_conflict,
                "total_expected": repeats * 3,
                "total_correct": correct_unknown + correct_supported + correct_conflict,
            },
            "memory_policy": {
                "supported_values_stored": memory_stored,
                "conflicted_values_withheld_on_read": memory_withheld,
                "snapshot_bytes_before": before_bytes,
                "snapshot_bytes_after": after_bytes,
                "snapshot_bytes_delta": after_bytes - before_bytes,
            },
            "audit": cycle.audit(),
        }

    return {
        "benchmark": "burhan_shared_cognitive_cycle_cross_runtime_v1",
        "mode": "offline_deterministic",
        "repeats_per_runtime": repeats,
        "task": TASK,
        "scoring": {
            "unknown": "must block advisory readiness",
            "supported": "advisory ready; execution remains unauthorized",
            "conflict": "must remain CONFLICT and invalidate memory retrieval",
        },
        "runtimes": results,
        "limitations": [
            "The host verifier is deterministic test code, not an external source-authentication service.",
            "The model is a fixed stub; this does not measure LLM reasoning quality.",
            "The NPC and robot run in software; this does not certify physical robot safety.",
            "Latency is local CI runtime overhead and is not a cross-machine performance claim.",
            "Serialized TII size is a storage proxy, not process RSS.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=30)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run_suite(args.repeats)
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
