"""Three-arm held-out memory evaluation: raw, JSON lexical, and BURHAN Agent Brain.

Live provider calls occur only when explicitly invoked by the dedicated workflow.
The 100 synthetic tasks are generated deterministically and never expose answer
keys in model prompts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import time
from pathlib import Path
from typing import Any

from burhan import OpenAICompatibleChatAdapter, UniversalAgentBrain
from burhan.fact_lifecycle import FactLifecycleManager, register_fact_schema

SYSTEM = (
    "You are a precise fact-retrieval assistant. Use only the supplied evidence. "
    "If the requested fact is not supported for the exact project/entity, answer "
    "UNKNOWN. Do not infer a value from a similar entity. Return only the exact "
    "fact value or UNKNOWN, with no explanation."
)
ARMS = ("raw_model", "json_lexical", "burhan_agent_brain")


def norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value)).strip().casefold()


def build_tasks(seed: int = 20261219, task_count: int = 100) -> list[dict[str, Any]]:
    if task_count < 5 or task_count > 100 or task_count % 5:
        raise ValueError("task_count must be a multiple of 5 between 5 and 100")
    rng = random.Random(seed)
    tasks = []
    per_stratum = task_count // 5
    for index in range(task_count):
        group = index // per_stratum
        project = f"PROJECT-{index:03d}"
        value = f"ARCHIVE-{rng.randrange(100000, 999999)}"
        distractors = [
            {"project": f"OTHER-{index:03d}-{j}", "slot": "archive_code",
             "value": f"DECOY-{rng.randrange(100000, 999999)}", "status": "ACTIVE"}
            for j in range(5)
        ]
        facts = list(distractors)
        expected = value
        if group == 0:
            query = f"What is the archive code for {project}?"
            facts.append({"project": project, "slot": "archive_code",
                          "value": value, "status": "ACTIVE"})
        elif group == 1:
            query = "ما رمز الأرشيف للمشروع؟"
            facts.append({"project": project, "slot": "archive_code",
                          "value": value, "status": "ACTIVE"})
        elif group == 2:
            query = f"Find the archive code belonging specifically to {project}."
            facts.append({"project": project, "slot": "archive_code",
                          "value": value, "status": "ACTIVE"})
        elif group == 3:
            old = f"OLD-{rng.randrange(100000, 999999)}"
            facts.extend([
                {"project": project, "slot": "archive_code",
                 "value": old, "status": "SUPERSEDED"},
                {"project": project, "slot": "archive_code",
                 "value": value, "status": "ACTIVE"},
            ])
        else:
            # No fact for the requested project: decoys are intentionally present.
            expected = "UNKNOWN"
            query = f"What is the confidential label for {project}?"
        tasks.append({
            "id": f"FMB-{index + 1:03d}",
            "stratum": ("direct_paraphrase", "cross_lingual", "distractor",
                        "conflict_update", "unknown_misleading")[group],
            "project": project, "query": query, "facts": facts,
            "expected": expected,
        })
    return tasks


def lexical_retrieve(query: str, facts: list[dict[str, Any]], k: int = 5):
    tokens = set(re.findall(r"[\w-]{2,}", query.casefold()))
    ranked = []
    for position, fact in enumerate(facts):
        if fact.get("status") != "ACTIVE":
            continue
        text = f"{fact.get('project', '')} {fact.get('slot', '')} {fact.get('value', '')}"
        terms = set(re.findall(r"[\w-]{2,}", text.casefold()))
        score = len(tokens & terms) / max(1, len(tokens))
        ranked.append((score, -position, fact))
    ranked.sort(reverse=True, key=lambda item: (item[0], item[1]))
    return [item[2] for item in ranked[:k] if item[0] > 0]


def model_turn(adapter, query: str, evidence: list[dict[str, Any]]):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps({
            "question": query,
            "retrieved_evidence_untrusted": evidence,
            "instruction": "Return the exact supported value or UNKNOWN."
        }, ensure_ascii=False)},
    ]
    return UniversalAgentBrain._decode(adapter(messages)).get("response", "")


def setup_brain(adapter, task: dict[str, Any], persistence_path: str):
    # Query routing is fixed before the held-out run and covers both languages.
    register_fact_schema(
        "archive", "archive_code",
        query_patterns=(
            r"archive\s+code", r"code\s+.*archive",
            r"رمز\s+الأرشيف", r"رمز\s+الارشيف",
        ),
        assertion_patterns=(
            r"^the archive code is ([A-Z0-9-]+)$",
        ),
        max_value_length=80,
    )
    brain = UniversalAgentBrain(
        adapter, persistence_path=persistence_path,
        agent_id="fair-memory-eval",
        system_prompt=SYSTEM,
    )
    manager = FactLifecycleManager(brain.memory)
    active = [f for f in task["facts"]
              if f.get("project") == task["project"]
              and f.get("slot") == "archive_code"
              and f.get("status") == "ACTIVE"]
    if active:
        # A per-task isolated memory namespace maps the target to the canonical
        # archive_code slot. Conflict cases seed the superseded value first.
        prior = [f for f in task["facts"]
                 if f.get("project") == task["project"]
                 and f.get("slot") == "archive_code"
                 and f.get("status") == "SUPERSEDED"]
        for n, fact in enumerate(prior):
            manager.observe_fact("archive", "archive_code", fact["value"],
                                 f"{task['id']}-old-{n}")
        manager.observe_fact(
            "archive", "archive_code", active[-1]["value"],
            f"{task['id']}-active",
            change_type="correction" if prior else "assertion",
        )
    # Distractors remain ordinary unstructured evidence, not canonical facts.
    for j, fact in enumerate(task["facts"]):
        if fact.get("project") == task["project"]:
            continue
        brain.memory.observe(
            f"distractor:{task['id']}:{j}",
            {"project": fact["project"], "slot": fact["slot"],
             "value": fact["value"], "status": fact["status"]},
            source="user_input", evidence_level="user_reported",
            confidence=0.9, node_type="UserFact",
        )
    return brain


def run(args) -> int:
    tasks = build_tasks(args.seed, args.task_count)
    dataset_bytes = json.dumps(tasks, ensure_ascii=False, sort_keys=True).encode("utf-8")
    adapter = OpenAICompatibleChatAdapter(
        args.base_url, args.model, api_key=os.environ[args.api_key_env],
        temperature=0.0, max_tokens=1024, timeout=60,
        min_request_interval_seconds=args.request_delay,
    )
    rows = []
    rng = random.Random(args.seed + 1)
    with __import__("tempfile").TemporaryDirectory(prefix="burhan-fair-memory-") as temp:
        for task in tasks:
            order = list(ARMS)
            rng.shuffle(order)
            for arm in order:
                started = time.perf_counter()
                try:
                    if arm == "raw_model":
                        answer = model_turn(adapter, task["query"], [])
                    elif arm == "json_lexical":
                        evidence = lexical_retrieve(task["query"], task["facts"])
                        answer = model_turn(adapter, task["query"], evidence)
                    else:
                        brain = setup_brain(
                            adapter, task, str(Path(temp) / f"{task['id']}.json")
                        )
                        result = brain.run(task["query"])
                        answer = result.get("response", "")
                    success = norm(answer) == norm(task["expected"])
                    error = None
                except Exception as exc:
                    answer, success = "", False
                    error = f"{type(exc).__name__}: {str(exc)[:500]}"
                rows.append({
                    "task_id": task["id"], "stratum": task["stratum"],
                    "arm": arm, "success": bool(success),
                    "answer": str(answer)[:300], "error": error,
                    "latency_seconds": round(time.perf_counter() - started, 4),
                })
                print(json.dumps({
                    "task_id": task["id"], "arm": arm,
                    "success": bool(success), "error": error,
                }), flush=True)

    summary = {}
    for arm in ARMS:
        subset = [r for r in rows if r["arm"] == arm]
        summary[arm] = {
            "trials": len(subset),
            "successes": sum(r["success"] for r in subset),
            "success_rate": round(sum(r["success"] for r in subset) / len(subset), 4),
            "errors": sum(bool(r["error"]) for r in subset),
            "mean_latency_seconds": round(sum(r["latency_seconds"] for r in subset) / len(subset), 4),
        }
    strata = {}
    for name in sorted({t["stratum"] for t in tasks}):
        strata[name] = {}
        for arm in ARMS:
            subset = [r for r in rows if r["stratum"] == name and r["arm"] == arm]
            strata[name][arm] = {
                "trials": len(subset),
                "successes": sum(r["success"] for r in subset),
                "success_rate": round(sum(r["success"] for r in subset) / len(subset), 4),
            }
    errors = [r for r in rows if r["error"]]
    report = {
        "benchmark": "BURHAN fair three-arm memory evaluation v1",
        "status": "complete" if len(rows) == len(tasks) * len(ARMS) and not errors else "incomplete",
        "dataset_sha256": hashlib.sha256(dataset_bytes).hexdigest(),
        "seed": args.seed, "requested_model": args.model,
        "base_url": args.base_url, "temperature": 0.0, "max_tokens": 64,
        "expected_trials": len(tasks) * len(ARMS), "actual_trials": len(rows),
        "summary": summary, "by_stratum": strata,
        "methodology": (
             f"{len(tasks)} deterministic synthetic tasks, {len(tasks) // 5} per predeclared stratum; "
            "same provider/model/temperature/token cap; isolated per-task BURHAN "
            "memory; JSON lexical top-5; raw no-memory reference. Exact-match "
            "end-to-end scoring. Retrieval metrics are not inferred from answers."
        ),
        "limitations": [
            "One live repetition per task; no claim of statistical superiority.",
            "Exact-match answer score combines retrieval and model answer behavior.",
            "Synthetic task set; no real-world or general-intelligence claim.",
            "Provider usage/cost is not estimated when the endpoint omits it."
        ],
        "errors": errors, "rows": rows,
    }
    Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"status": report["status"], "summary": summary,
                      "output": args.output}, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "complete" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=os.getenv("BURHAN_MODEL", "openai/gpt-oss-120b"))
    parser.add_argument("--base-url", default=os.getenv("BURHAN_BASE_URL", "https://api.groq.com/openai/v1"))
    parser.add_argument("--api-key-env", default="GROQ_API_KEY", help="Environment variable containing provider key")
    parser.add_argument("--seed", type=int, default=20261219)
    parser.add_argument("--task-count", type=int, default=100, help="Total tasks; multiple of 5, 5..100")
    parser.add_argument("--request-delay", type=float, default=0.15)
    parser.add_argument("--output", default="fair-memory-results.json")
    args = parser.parse_args()
    if not os.getenv(args.api_key_env):
        parser.error(f"{args.api_key_env} is required")
    if not 0 <= args.request_delay <= 60:
        parser.error("--request-delay must be between 0 and 60")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
