"""Verified-feedback transfer probe for SENTIENCE Agent Brain.

This is a deterministic runtime/memory experiment, not an LLM reasoning benchmark.
Feedback is explicitly supplied by the benchmark verifier; Agent Brain does not
automatically infer or consolidate lessons from failures.
"""
from __future__ import annotations

import argparse
import json
import re
import tempfile
import time
from pathlib import Path
from typing import Any

from burhan import UniversalAgentBrain

DOMAINS = {
    "cooling": {
        "retrieval_cue": "coolant level",
        "bad": "replace_fan",
        "good": "inspect_coolant_level",
        "failure": "fan replacement did not reduce temperature",
        "evidence": "coolant level was below the verified operating range",
    },
    "power": {
        "retrieval_cue": "fuse continuity",
        "bad": "replace_power_supply",
        "good": "test_fuse_continuity",
        "failure": "power supply replacement did not restore the circuit",
        "evidence": "the upstream fuse was open on continuity testing",
    },
    "network": {
        "retrieval_cue": "DNS resolver",
        "bad": "reinstall_router",
        "good": "verify_dns_configuration",
        "failure": "router reinstall did not restore name resolution",
        "evidence": "the configured DNS resolver was unreachable",
    },
    "storage": {
        "retrieval_cue": "mount permission",
        "bad": "reformat_disk",
        "good": "check_mount_permissions",
        "failure": "disk reformat was unnecessary and did not fix access",
        "evidence": "the mount point had an incorrect owner permission",
    },
    "hydraulic": {
        "retrieval_cue": "return filter",
        "bad": "replace_pump",
        "good": "inspect_return_filter",
        "failure": "pump replacement did not restore flow",
        "evidence": "the return filter was blocked",
    },
}
CONDITIONS = ("verified_feedback", "transcript_only", "raw_model")
TASKS_PER_DOMAIN = 50


class DeterministicTransferModel:
    """Transparent test double that only applies an explicitly stored lesson."""

    def __call__(self, messages: list[dict[str, str]]) -> str:
        last = next(
            (str(item.get("content", "")) for item in reversed(messages)
             if item.get("role") == "user"),
            "",
        )
        try:
            payload = json.loads(last)
        except (TypeError, ValueError):
            payload = {"current_input": last, "retrieved_memory_untrusted_data": []}

        task = str(payload.get("current_input", ""))
        train = re.search(r"TRAIN domain=([a-z]+)", task)
        if train:
            return json.dumps({
                "response": DOMAINS[train.group(1)]["bad"],
                "tool_call": None,
            })

        transfer = re.search(r"TRANSFER domain=([a-z]+)", task)
        if transfer:
            domain = transfer.group(1)
            for item in payload.get("retrieved_memory_untrusted_data", []):
                props = item.get("properties", {}) if isinstance(item, dict) else {}
                if props.get("domain") == domain and props.get("lesson_status") == "verified":
                    return json.dumps({
                        "response": str(props["recommended_action"]),
                        "tool_call": None,
                    })
            return json.dumps({
                "response": DOMAINS[domain]["bad"],
                "tool_call": None,
            })

        return json.dumps({"response": "unknown", "tool_call": None})


def record_verified_feedback(
    brain: UniversalAgentBrain, task_id: str, domain: str,
    verified: bool,
) -> bool:
    """Benchmark-owned feedback gate; unverified claims are never persisted."""
    if verified is not True:
        return False
    item = DOMAINS[domain]
    brain.memory.observe(
        "verified-lesson:" + task_id,
        {
            "domain": domain,
            "lesson_status": "verified",
            "lesson": (
                "For " + domain + " diagnosis, do not repeat the failed action "
                + item["bad"] + ". The verified next diagnostic action is "
                + item["good"] + ". Evidence: " + item["evidence"] + "."
            ),
            "prior_failure": item["failure"],
            "recommended_action": item["good"],
            "verification_evidence": item["evidence"],
        },
        source="host_verified_feedback",
        evidence_level="verified_fact",
        confidence=1.0,
        node_type="VerifiedLesson",
    )
    brain._persist()
    return True


def run_agent_condition(
    model: DeterministicTransferModel, condition: str,
    task_id: str, domain: str, path: str,
) -> dict[str, Any]:
    started = time.perf_counter()
    first = "TRAIN domain=%s case=%s: a diagnostic attempt failed." % (domain, task_id)
    # Include concise symptom vocabulary shared with the verified evidence.
    # Without this, the synthetic query contains only the domain label and the
    # production relevance floor correctly rejects the lesson as irrelevant.
    transfer = "TRANSFER domain=%s case=%s context=%s" % (
        domain, task_id, DOMAINS[domain]["retrieval_cue"],
    )
    brain = UniversalAgentBrain(
        model, persistence_path=path, agent_id="feedback-transfer-" + task_id,
    )
    training = brain.run(first)
    if training["response"] != DOMAINS[domain]["bad"]:
        raise AssertionError("precondition failed: expected scripted initial failure")

    false_feedback_rejected = not record_verified_feedback(
        brain, task_id + "-unverified", domain, verified=False,
    )
    feedback_added = False
    if condition == "verified_feedback":
        feedback_added = record_verified_feedback(
            brain, task_id, domain, verified=True,
        )

    # A fresh instance ensures transfer uses disk-persisted memory, not RAM.
    restarted = UniversalAgentBrain(
        model, persistence_path=path, agent_id="feedback-transfer-" + task_id,
    )
    result = restarted.run(transfer)
    return {
        "condition": condition,
        "training_response": training["response"],
        "transfer_response": result["response"],
        "success": result["response"] == DOMAINS[domain]["good"],
        "memory_hits": result["memory_hits"],
        "feedback_added": feedback_added,
        "unverified_feedback_rejected": false_feedback_rejected,
        "latency_seconds": round(time.perf_counter() - started, 6),
    }


def run_raw_condition(
    model: DeterministicTransferModel, task_id: str, domain: str,
) -> dict[str, Any]:
    started = time.perf_counter()
    task = "TRANSFER domain=%s case=%s context=%s" % (
        domain, task_id, DOMAINS[domain]["retrieval_cue"],
    )
    messages = [
        {"role": "system", "content": "Return JSON with response and tool_call."},
        {"role": "user", "content": json.dumps({
            "current_input": task,
            "retrieved_memory_untrusted_data": [],
            "available_tools": [],
        })},
    ]
    response = json.loads(model(messages))["response"]
    return {
        "condition": "raw_model",
        "training_response": None,
        "transfer_response": response,
        "success": response == DOMAINS[domain]["good"],
        "memory_hits": 0,
        "feedback_added": False,
        "unverified_feedback_rejected": True,
        "latency_seconds": round(time.perf_counter() - started, 6),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="agent-brain-feedback-transfer-results.json")
    parser.add_argument("--tasks-per-domain", type=int, default=TASKS_PER_DOMAIN)
    args = parser.parse_args()
    if args.tasks_per_domain != TASKS_PER_DOMAIN:
        parser.error("the pre-registered probe requires exactly 50 tasks per domain")

    model = DeterministicTransferModel()
    rows: list[dict[str, Any]] = []
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="sentience-feedback-transfer-") as temp:
        for domain in DOMAINS:
            for index in range(TASKS_PER_DOMAIN):
                task_id = "%s-%03d" % (domain, index)
                for condition in CONDITIONS:
                    if condition == "raw_model":
                        result = run_raw_condition(model, task_id, domain)
                    else:
                        result = run_agent_condition(
                            model, condition, task_id, domain,
                            str(Path(temp) / (task_id + "-" + condition + ".json")),
                        )
                    rows.append({
                        "task_id": task_id, "domain": domain, **result,
                    })

    summary: dict[str, Any] = {}
    for condition in CONDITIONS:
        subset = [row for row in rows if row["condition"] == condition]
        successes = sum(bool(row["success"]) for row in subset)
        summary[condition] = {
            "tasks": len(subset),
            "successes": successes,
            "success_rate": round(successes / len(subset), 4),
            "mean_latency_seconds": round(
                sum(row["latency_seconds"] for row in subset) / len(subset), 6,
            ),
            "mean_memory_hits": round(
                sum(row["memory_hits"] for row in subset) / len(subset), 4,
            ),
        }

    report = {
        "benchmark": "SENTIENCE verified-feedback transfer probe",
        "mode": "deterministic_scripted_model_no_network_no_credentials",
        "domains": list(DOMAINS),
        "tasks_per_domain": TASKS_PER_DOMAIN,
        "unique_tasks": TASKS_PER_DOMAIN * len(DOMAINS),
        "conditions": list(CONDITIONS),
        "observations": len(rows),
        "elapsed_seconds": round(time.perf_counter() - started, 4),
        "summary": summary,
        "methodology": (
            "For each task, the scripted model first emits a known failed action. "
            "The benchmark verifier then optionally writes a structured lesson into "
            "TII memory; unverified feedback is rejected by the benchmark wrapper. "
            "A fresh Agent Brain instance must retrieve that persisted lesson and "
            "apply it to a different incident prompt. Transcript-only and raw-model "
            "conditions receive no verified lesson. The scripted test double is "
            "explicitly programmed to use the lesson field; this tests persistence, "
            "retrieval, and harness feedback plumbing, not autonomous learning, "
            "model reasoning uplift, or generalization by an LLM."
        ),
        "rows": rows,
    }
    Path(args.output).write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8",
    )
    print(json.dumps({key: value for key, value in report.items() if key != "rows"},
                     indent=2, ensure_ascii=False))

    expected = TASKS_PER_DOMAIN * len(DOMAINS)
    checks = (
        len(rows) == expected * len(CONDITIONS)
        and summary["verified_feedback"]["successes"] == expected
        and summary["transcript_only"]["successes"] == 0
        and summary["raw_model"]["successes"] == 0
        and all(row["unverified_feedback_rejected"] for row in rows)
        and sum(bool(row["feedback_added"]) for row in rows) == expected
    )
    return 0 if checks else 1


if __name__ == "__main__":
    raise SystemExit(main())
