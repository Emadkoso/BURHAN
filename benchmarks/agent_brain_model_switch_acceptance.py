"""Cross-provider persistence acceptance: Cerebras <-> Gemini.

Uses one isolated TII store and recreates the Agent Brain between every turn.
The live CLI requires explicit environment credentials; importing this module is offline.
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

CEREBRAS_BASE_URL = "https://api.cerebras.ai/v1"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
ARCHIVE_CODE = "CBR-ORBIT-7319"
SYNTHETIC_REFERENCE = "GEM-VAULT-2846"


def _new_brain(adapter: Any, state_path: str) -> UniversalAgentBrain:
    return UniversalAgentBrain(
        model=adapter,
        persistence_path=state_path,
        agent_id="model-switch-acceptance",
        max_tool_calls=0,
        max_requests_per_minute=20,
        max_estimated_tokens_per_run=6000,
    )


def _contains_exact(answer: Any, expected: str) -> bool:
    return expected.casefold() in str(answer).casefold()


def run_acceptance(
    cerebras_adapter: Any,
    gemini_adapter: Any,
    state_path: str,
    brain_factory: Callable[..., UniversalAgentBrain] = _new_brain,
) -> dict[str, Any]:
    """Run C -> G -> G -> C -> G against exactly the same persisted store."""
    path = Path(state_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    phases = [
        ("cerebras_write_archive", cerebras_adapter,
         "Remember archive code: " + ARCHIVE_CODE + ".", "write",
         ("archive", "archive_code"), ARCHIVE_CODE),
        ("gemini_recall_archive", gemini_adapter,
         "What is the archive code? Reply with only the exact code.", "recall",
         ("archive", "archive_code"), ARCHIVE_CODE),
        ("gemini_write_reference", gemini_adapter,
         "Remember this synthetic reference: " + SYNTHETIC_REFERENCE + ".", "write",
         ("synthetic", "reference"), SYNTHETIC_REFERENCE),
        ("cerebras_recall_reference", cerebras_adapter,
         "What is the synthetic reference? Reply with only the exact reference.", "recall",
         ("synthetic", "reference"), SYNTHETIC_REFERENCE),
        ("gemini_recall_archive_after_switch_back", gemini_adapter,
         "What is the archive code? Reply with only the exact code.", "recall",
         ("archive", "archive_code"), ARCHIVE_CODE),
    ]

    for phase, adapter, prompt, kind, fact_key, expected in phases:
        started = time.perf_counter()
        row: dict[str, Any] = {
            "phase": phase,
            "provider": "cerebras" if adapter is cerebras_adapter else "gemini",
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
        "benchmark": "BURHAN Cerebras-Gemini Model Switch Acceptance",
        "schema_version": 1,
        "evaluation_mode": (
            "live_provider"
            if isinstance(cerebras_adapter, OpenAICompatibleChatAdapter)
            and isinstance(gemini_adapter, OpenAICompatibleChatAdapter)
            else "offline_fake_adapter"
        ),
        "sequence": ["Cerebras", "Gemini", "Gemini", "Cerebras", "Gemini"],
        "same_persistent_store": True,
        "runtime_recreated_between_phases": True,
        "expected_phases": len(phases),
        "completed_phases": completed,
        "successes": sum(bool(row["success"]) for row in rows),
        "passed": completed == len(phases) and all(row["success"] for row in rows),
        "state_file_exists": path.exists(),
        "rows": rows,
        "limitations": [
            "This validates one local TII store across the tested providers and model IDs.",
            "It does not establish equivalent reasoning quality between providers.",
            "It does not validate concurrent writers, remote deployment, or every memory schema.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cerebras-model", default=os.environ.get(
        "CEREBRAS_MODEL", "qwen-3.8-27b"
    ))
    parser.add_argument("--gemini-model", default=os.environ.get(
        "GEMINI_MODEL", "gemini-3.5-flash-lite"
    ))
    parser.add_argument("--request-delay-seconds", type=float, default=1.0)
    parser.add_argument("--output", default="burhan-model-switch-acceptance.json")
    args = parser.parse_args()

    cerebras_key = os.environ.get("CEREBRAS_API_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if not cerebras_key or not gemini_key:
        raise SystemExit(
            "Set CEREBRAS_API_KEY and GEMINI_API_KEY in the environment. "
            "Never paste either key into chat or commit it."
        )
    if args.request_delay_seconds < 0:
        raise SystemExit("--request-delay-seconds cannot be negative")

    cerebras = OpenAICompatibleChatAdapter(
        base_url=CEREBRAS_BASE_URL,
        model=args.cerebras_model,
        api_key=cerebras_key,
        temperature=0.0,
        max_tokens=128,
        max_retries=0,
        min_request_interval_seconds=args.request_delay_seconds,
    )
    gemini = OpenAICompatibleChatAdapter(
        base_url=GEMINI_BASE_URL,
        model=args.gemini_model,
        api_key=gemini_key,
        temperature=0.0,
        max_tokens=128,
        max_retries=0,
        min_request_interval_seconds=args.request_delay_seconds,
    )

    with tempfile.TemporaryDirectory(prefix="burhan-model-switch-") as temp_dir:
        state_path = str(Path(temp_dir) / "shared-tii-state.json")
        report = run_acceptance(cerebras, gemini, state_path)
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
