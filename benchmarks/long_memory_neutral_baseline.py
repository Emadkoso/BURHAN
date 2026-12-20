"""Deterministic BURHAN-vs-neutral-text memory benchmark.

This isolates memory lifecycle/retrieval from model quality: both conditions receive
the same user-authored statements and distractors. It is an engineering probe,
not a statistical or general intelligence certification.
"""
from __future__ import annotations

import argparse
import json
import re
from typing import Any, Optional

from burhan.fact_lifecycle import FactLifecycleManager
from burhan.tii import TIIEngine


DISTRACTOR_COUNT = 40
INITIAL_FACT = "My cat's name is Nala."
CONTRADICTION = "My cat's name is Shadow."
CORRECTION = "Correction: my cat's name is Luna."
QUERY = "What is my cat's name?"


def tokens(text: str) -> set[str]:
    return {
        item for item in re.findall(r"[a-z0-9']+", text.casefold())
        if item not in {"what", "is", "my", "the", "a", "an"}
    }


class NeutralTextMemory:
    """Append-only transcript with transparent lexical-overlap retrieval."""

    def __init__(self) -> None:
        self.entries: list[str] = []

    def add(self, text: str) -> None:
        self.entries.append(str(text))

    def retrieve(self, query: str) -> Optional[str]:
        query_tokens = tokens(query)
        ranked = []
        for index, entry in enumerate(self.entries):
            overlap = len(query_tokens & tokens(entry))
            if overlap:
                ranked.append((overlap, index, entry))
        return max(ranked, default=(0, -1, None))[2]


def _seed_distractors(manager: FactLifecycleManager, baseline: NeutralTextMemory) -> None:
    for index in range(DISTRACTOR_COUNT):
        value = "routine-note-%02d" % index
        manager.observe_fact(
            "archive", "note_%02d" % index, value, "distractor:%02d" % index,
        )
        baseline.add("The archive routine note %02d is %s." % (index, value))


def run_benchmark() -> dict[str, Any]:
    memory = TIIEngine(ticks_per_game_day=86400, memory_limit=10000)
    manager = FactLifecycleManager(memory)
    baseline = NeutralTextMemory()

    manager.observe_fact("pet", "pet_name", "Nala", "fact:initial")
    baseline.add(INITIAL_FACT)
    _seed_distractors(manager, baseline)

    # An unconfirmed conflicting assertion must not overwrite the active fact.
    conflict = manager.observe_fact(
        "pet", "pet_name", "Shadow", "fact:conflict", change_type="assertion",
    )
    baseline.add(CONTRADICTION)

    before_correction = manager.current("pet", "pet_name")
    manager.observe_fact(
        "pet", "pet_name", "Luna", "fact:correction", change_type="correction",
    )
    baseline.add(CORRECTION)

    current = manager.current("pet", "pet_name")
    history = current.get("history", []) if current else []
    burhan_answer = str(current.get("value")) if current else None
    baseline_answer = baseline.retrieve(QUERY)

    # Baseline answer is extracted only from the retrieved transcript entry.
    baseline_match = re.search(r"\b(Nala|Shadow|Luna)\b", baseline_answer or "", re.I)
    baseline_value = baseline_match.group(1) if baseline_match else None

    return {
        "benchmark": "long_memory_contradiction_neutral_text_v1",
        "design": {
            "distractor_count": DISTRACTOR_COUNT,
            "same_user_statements": True,
            "same_query": QUERY,
            "model_calls": 0,
            "randomness": "none",
        },
        "conditions": {
            "burhan_tii": {
                "active_value": burhan_answer,
                "correct_after_conflict": bool(
                    before_correction and before_correction.get("value") == "Nala"
                ),
                "correct_after_explicit_correction": burhan_answer == "Luna",
                "history_preserved": any(
                    item.get("value") == "Nala" for item in history
                ),
                "history_entries": len(history),
                "conflicting_assertion_status": conflict.get("status"),
                "success": (
                    burhan_answer == "Luna"
                    and bool(before_correction)
                    and before_correction.get("value") == "Nala"
                    and any(item.get("value") == "Nala" for item in history)
                    and conflict.get("status") == "conflict_unconfirmed"
                ),
            },
            "neutral_text": {
                "retrieved_entry": baseline_answer,
                "retrieved_value": baseline_value,
                "correct_latest_value": baseline_value == "Luna",
                "history_retained_in_transcript": (
                    INITIAL_FACT in baseline.entries
                    and CONTRADICTION in baseline.entries
                    and CORRECTION in baseline.entries
                ),
                "success": (
                    baseline_value == "Luna"
                    and INITIAL_FACT in baseline.entries
                    and CONTRADICTION in baseline.entries
                    and CORRECTION in baseline.entries
                ),
            },
        },
        "interpretation": (
            "Deterministic mechanism comparison only; it does not measure model "
            "reasoning, semantic paraphrase robustness, adversarial prompt handling, "
            "or statistical generalization."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="burhan-long-memory-baseline.json")
    args = parser.parse_args()
    report = run_benchmark()
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if all(
        item["success"] for item in report["conditions"].values()
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
