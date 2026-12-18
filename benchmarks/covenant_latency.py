"""Covenant Python-path latency benchmark: 1,000 decisions per domain and audit mode.

NPC/Agent/Robot are workload labels using the same Python kernel, not actual
Unity, production Agent, ROS 2 or hardware integrations. SQLite mode includes
the durable audit store with WAL and synchronous=FULL.
"""
from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import time
from pathlib import Path

from sentience.covenant import CovenantKernel
from sentience.covenant_audit import SQLiteAuditStore


PROFILES = {
    "npc": {"action": "npc.move", "budget_ms": 16.6},
    "agent": {"action": "agent.tool_call", "budget_ms": None},
    "robot": {"action": "robot.intent", "budget_ms": 10.0},
}


def percentile(values, percent):
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round((percent / 100) * (len(ordered) - 1)))))
    return ordered[index]


def run_profile(domain, count, audit_mode):
    profile = PROFILES[domain]
    with tempfile.TemporaryDirectory(prefix="covenant-latency-") as temp_dir:
        store = None
        if audit_mode == "sqlite":
            store = SQLiteAuditStore(str(Path(temp_dir) / "audit.sqlite"))
        kernel = CovenantKernel(
            adapter_id="latency-benchmark-" + domain,
            domain=domain,
            session_id="latency-" + domain,
            policy_profile_id="latency-benchmark-v1",
            audit_store=store,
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
        audit_valid = kernel.verify_audit_chain()
        if store is not None:
            audit_valid = audit_valid and store.verify(kernel.session_id)
            store.close()
        if not audit_valid:
            raise RuntimeError("audit verification failed during latency benchmark")
        budget = profile["budget_ms"]
        return {
            "domain_label": domain,
            "audit_mode": audit_mode,
            "decisions": count,
            "implementation": "shared Python reference kernel",
            "p50_ms": statistics.median(samples_ms),
            "p95_ms": percentile(samples_ms, 95),
            "p99_ms": p99,
            "max_ms": max(samples_ms),
            "p99_budget_share_percent": None if budget is None else (p99 / budget) * 100,
            "budget_ms": budget,
            "audit_events": len(kernel.audit_events),
            "audit_chain_valid": audit_valid,
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", type=int, default=1000)
    args = parser.parse_args()
    if args.decisions != 1000:
        parser.error("the preregistered run is exactly 1000 decisions per profile")
    results = [
        run_profile(domain, args.decisions, audit_mode)
        for domain in ("npc", "agent", "robot")
        for audit_mode in ("memory", "sqlite")
    ]
    print(json.dumps({
        "benchmark": "covenant-python-latency-v1",
        "scope_warning": "synthetic Python microbenchmark; not domain integration latency",
        "results": results,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
