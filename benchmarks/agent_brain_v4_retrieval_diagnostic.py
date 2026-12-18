"""Read-only retrieval trace for an existing Agent Brain persistence snapshot.

This diagnostic does not modify memory, thresholds, ranking, or retrieval policy.
It reports whether the snapshot exists and the pre-selection candidate gate trace.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from burhan import UniversalAgentBrain


def diagnose_snapshot(
    storage_path: str,
    query: str,
    *,
    recall_limit: int = 5,
    expected_value: str | None = None,
) -> dict[str, Any]:
    """Reload a snapshot and expose ranked candidates plus their existing gate decisions."""
    path = Path(storage_path).expanduser()
    storage_exists = path.is_file()
    report: dict[str, Any] = {
        "storage_exists": storage_exists,
        "storage_file": path.name,
        "expected_value_present_on_disk": None,
        "query": query,
        "candidate_top_k": [],
        "selected_candidate_ids": [],
        "retrieval_warning": None,
    }
    if not storage_exists:
        report["status"] = "snapshot_missing"
        return report

    snapshot_text = path.read_text(encoding="utf-8")
    if expected_value is not None:
        report["expected_value_present_on_disk"] = str(expected_value) in snapshot_text

    # A no-op model guarantees this diagnostic cannot make a provider request.
    brain = UniversalAgentBrain(
        model=lambda _messages: json.dumps(
            {"response": "", "tool_call": None}, ensure_ascii=False
        ),
        persistence_path=str(path),
        recall_limit=recall_limit,
    )
    scored: list[dict[str, Any]] = []
    selected = brain._recall(query, diagnostics=scored)
    scored.sort(
        key=lambda item: (
            float(item.get("relevance", 0.0)),
            str(item.get("id", "")),
        ),
        reverse=True,
    )

    trace = []
    for rank, item in enumerate(scored[: max(1, int(recall_limit))], start=1):
        accepted = bool(item.get("accepted", False))
        threshold = item.get("threshold")
        relevance = item.get("relevance")
        reason = (
            "passed_retrieval_threshold"
            if accepted
            else "below_retrieval_threshold"
        )
        trace.append({
            "rank": rank,
            "candidate_id": item.get("id"),
            "score": relevance,
            "threshold": threshold,
            "semantic_similarity": item.get("semantic_similarity"),
            "lexical_coverage": item.get("lexical_coverage"),
            "reranker_score": item.get("reranker_score"),
            "gate_decision": "ACCEPT" if accepted else "REJECT",
            "reason": reason,
        })

    report.update({
        "status": "diagnosed",
        "candidate_top_k": trace,
        "selected_candidate_ids": [
            str(item.get("id"))
            for item in selected if isinstance(item, dict) and item.get("id") is not None
        ],
        "retrieval_warning": brain._retrieval_warning,
        "candidate_scores_observed": len(scored),
        "semantic_retrieval_active": any(
            item.get("semantic_similarity") is not None for item in scored
        ),
        "reranker_active": any(
            item.get("reranker_score") is not None for item in scored
        ),
    })
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read-only offline Agent Brain retrieval diagnostics"
    )
    parser.add_argument("--storage-path", required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--recall-limit", type=int, default=5)
    parser.add_argument("--expected-value")
    args = parser.parse_args()
    print(json.dumps(
        diagnose_snapshot(
            args.storage_path, args.query, recall_limit=args.recall_limit,
            expected_value=args.expected_value,
        ),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
