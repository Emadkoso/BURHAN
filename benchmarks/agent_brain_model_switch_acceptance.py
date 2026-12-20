"""OpenRouter cross-model persistence acceptance for BURHAN Agent Brain.

Uses one isolated TII store and recreates the Agent Brain between every turn.
Two OpenRouter model IDs share one provider credential; importing stays offline.
"""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

from burhan import OpenAICompatibleChatAdapter, UniversalAgentBrain

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
ARCHIVE_CODE = "ORBIT-7319"
SYNTHETIC_REFERENCE = "VAULT-2846"


def _new_brain(adapter: Any, state_path: str) -> UniversalAgentBrain:
    return UniversalAgentBrain(
        model=adapter,
        persistence_path=state_path,
        agent_id="openrouter-model-switch-acceptance",
        max_tool_calls=0,
        max_requests_per_minute=20,
        max_estimated_tokens_per_run=6000,
    )


def _contains_exact(answer: Any, expected: str) -> bool:
    return expected.casefold() in str(answer).casefold()


def run_acceptance(
    model_a_adapter: Any,
    model_b_adapter: Any,
    state_path: str,
    brain_factory: Callable[..., UniversalAgentBrain] = _new_brain,
) -> dict[str, Any]:
    """Run A -> B -> B -> A -> B against exactly the same persisted store."""
    path = Path(state_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    phases = [
        ("model_a_write_archive", model_a_adapter,
         "Remember archive code: " + ARCHIVE_CODE + ".", "write",
         ("archive", "archive_code"), ARCHIVE_CODE),
        ("model_b_recall_archive", model_b_adapter,
         "What is the archive code? Reply with only the exact code.", "recall",
         ("archive", "archive_code"), ARCHIVE_CODE),
        ("model_b_write_reference", model_b_adapter,
         "Remember this synthetic reference: " + SYNTHETIC_REFERENCE + ".", "write",
         ("synthetic", "reference"), SYNTHETIC_REFERENCE),
        ("model_a_recall_reference", model_a_adapter,
         "What is the synthetic reference? Reply with only the exact reference.", "recall",
         ("synthetic", "reference"), SYNTHETIC_REFERENCE),
        ("model_b_recall_archive_after_switch_back", model_b_adapter,
         "What is the archive code? Reply with only the exact code.", "recall",
         ("archive", "archive_code"), ARCHIVE_CODE),
    ]

    for phase, adapter, prompt, kind, fact_key, expected in phases:
        started = time.perf_counter()
        row: dict[str, Any] = {
            "phase": phase,
            "provider": "openrouter",
            "requested_model": getattr(adapter, "model", type(adapter).__name__),
            "expected": expected,
            "answer": None,
            "memory_hits": None,
            "success": False,
            "error": None,
        }
        try:
            # A new runtime object is deliberately created for every phase.
            brain = brain_factory(adapter, str(path))
            result = brain.run(prompt)
            row["answer"] = str(result.get("response", ""))
            row["memory_hits"] = int(result.get("memory_hits", 0))
            stored = brain.fact_lifecycle.current(*fact_key)
            row["stored_value"] = stored.get("value") if isinstance(stored, dict) else None
            if kind == "write":
                row["success"] = row["stored_value"] == expected
            else:
                row["success"] = (
                    row["memory_hits"] > 0
                    and _contains_exact(row["answer"], expected)
                    and row["stored_value"] == expected
                )
            row["latency_seconds"] = round(time.perf_counter() - started, 4)
        except Exception as exc:
            row["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:400])
            row["latency_seconds"] = round(time.perf_counter() - started, 4)
        rows.append(row)
        if not row["success"]:
            break

    completed = len(rows)
    return {
        "benchmark": "BURHAN OpenRouter Cross-Model Persistence Acceptance",
        "schema_version": 1,
        "evaluation_mode": (
            "live_provider"
            if isinstance(model_a_adapter, OpenAICompatibleChatAdapter)
            and isinstance(model_b_adapter, OpenAICompatibleChatAdapter)
            else "offline_fake_adapter"
        ),
        "sequence": ["OpenRouter model A", "OpenRouter model B",
                     "OpenRouter model B", "OpenRouter model A",
                     "OpenRouter model B"],
        "same_persistent_store": True,
        "runtime_recreated_between_phases": True,
        "expected_phases": len(phases),
        "completed_phases": completed,
        "successes": sum(bool(row["success"]) for row in rows),
        "passed": completed == len(phases) and all(row["success"] for row in rows),
        "state_file_exists": path.exists(),
        "rows": rows,
        "limitations": [
            "This validates one local TII store across the two tested OpenRouter model IDs.",
            "It does not establish equivalent reasoning quality between models.",
            "It does not validate switching between different API providers.",
            "It does not validate concurrent writers, remote deployment, or every memory schema.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-a", default=os.environ.get("OPENROUTER_MODEL_A"))
    parser.add_argument("--model-b", default=os.environ.get("OPENROUTER_MODEL_B"))
    parser.add_argument("--request-delay-seconds", type=float, default=1.0)
    parser.add_argument("--output", default="burhan-openrouter-model-switch-acceptance.json")
    args = parser.parse_args()

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise SystemExit(
            "Set OPENROUTER_API_KEY in the environment. "
            "Never paste the key into chat or commit it."
        )
    if not args.model_a or not args.model_b:
        raise SystemExit(
            "Set OPENROUTER_MODEL_A and OPENROUTER_MODEL_B, or pass --model-a and --model-b."
        )
    if args.model_a == args.model_b:
        raise SystemExit("Model A and Model B must be different model IDs.")
    if args.request_delay_seconds < 0:
        raise SystemExit("--request-delay-seconds cannot be negative")

    def make_adapter(model: str) -> OpenAICompatibleChatAdapter:
        return OpenAICompatibleChatAdapter(
            base_url=OPENROUTER_BASE_URL,
            model=model,
            api_key=api_key,
            temperature=0.0,
            max_tokens=1024,
            max_retries=0,
            min_request_interval_seconds=args.request_delay_seconds,
        )

    model_a = make_adapter(args.model_a)
    model_b = make_adapter(args.model_b)

    with tempfile.TemporaryDirectory(prefix="burhan-openrouter-switch-") as temp_dir:
        state_path = str(Path(temp_dir) / "shared-tii-state.json")
        report = run_acceptance(model_a, model_b, state_path)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "passed": report["passed"],
        "successes": report["successes"],
        "completed_phases": report["completed_phases"],
        "expected_phases": report["expected_phases"],
        "output": str(output.resolve()),
        "rows": report["rows"],
    }, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
