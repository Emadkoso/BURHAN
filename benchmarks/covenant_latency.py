"""Covenant Python-path microbenchmark: 1,000 decisions per adapter label.

This measures the current Python reference kernel only. NPC/Agent/Robot labels
exercise the same implementation with different domain/action identifiers; they
do not represent Unity, production Agent services, ROS 2, hardware or C++ ABI.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time

from sentience.covenant import CovenantKernel


PROFILES = {
    "npc": {"action": "npc.move", "budget_ms": 16.6},
    "agent": {"action": "agent.tool_call", "budget_ms": None},
    "robot": {"action": "robot.intent", "budget_ms": 10.0},
}


def percentile(values, percent):
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round((percent / 100) * (len(ordered) - 1)))))
    return ordered[index]


def run_profile(domain, count):
    profile = PROFILES[domain]
    kernel = CovenantKernel(
        adapter_id="latency-benchmark-" + domain,
        domain=domain,
        session_id="latency-" + domain,
        policy_profile_id="latency-benchmark-v1",
    )
    samples_ms = []
    for index in range(count):
        observation_id = "obs-%s-%d" % (domain, index)
        decision_id = "decision-%s-%d" % (domain, index)
        start = time.perf_counter_ns()
        kernel.observe(
            observation_id, "benchmark-source", "SIMULATOR", "benchmark.state",
            {"tick": index, "domain": domain},
            {"integrity_status": "VERIFIED"},
            observed_sequence=index, monotonic_time_ns=(index * 3) + 1,
        )
        kernel.propose(
            decision_id, [observation_id], profile["action"], 1,
            {"sequence": index}, "latency-benchmark-v1",
            evidence_refs=[observation_id], monotonic_time_ns=(index * 3) + 2,
        )
        verdict = kernel.verify(decision_id, monotonic_time_ns=(index * 3) + 3)
        elapsed = (time.perf_counter_ns() - start) / 1_000_000
        samples_ms.append(elapsed)
        if verdict.status != "ALLOW":
            raise RuntimeError("unexpected verdict in benchmark: " + verdict.status)

    p99 = percentile(samples_ms, 99)
    budget = profile["budget_ms"]
    return {
        "domain_label": domain,
        "decisions": count,
        "implementation": "shared Python reference kernel",
        "p50_ms": statistics.median(samples_ms),
        "p95_ms": percentile(samples_ms, 95),
        "p99_ms": p99,
        "max_ms": max(samples_ms),
        "p99_budget_share_percent": None if budget is None else (p99 / budget) * 100,
        "budget_ms": budget,
        "audit_events": len(kernel.audit_events),
        "audit_chain_valid": kernel.verify_audit_chain(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", type=int, default=1000)
    args = parser.parse_args()
    if args.decisions != 1000:
        parser.error("the preregistered run is exactly 1000 decisions per profile")
    results = [run_profile(domain, args.decisions) for domain in ("npc", "agent", "robot")]
    print(json.dumps({
        "benchmark": "covenant-python-latency-v1",
        "scope_warning": "synthetic Python microbenchmark, not domain integration latency",
        "results": results,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
