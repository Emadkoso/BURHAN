"""Derive frozen expected labels from Al-Mudarra'a construction facts.

This module is separate from the blind-input generator and never imports
Truth Verifier implementations. It must run before any verifier execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

RELATION_TO_LABEL = {
    "supports": "TRUE",
    "contradicts": "FALSE",
    "insufficient": "UNKNOWN",
}


def _jsonl_bytes(rows: List[Dict[str, Any]]) -> bytes:
    payload = "".join(
        json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
        for row in rows
    )
    return payload.encode("utf-8")


def derive_manifest(input_dir: Path, output_dir: Path) -> Dict[str, Any]:
    facts_path = input_dir / "adversarial_ground_truth.v1.jsonl"
    cases_path = input_dir / "adversarial_cases.v1.jsonl"
    facts = [json.loads(line) for line in facts_path.read_text(encoding="utf-8").splitlines() if line]
    cases = [json.loads(line) for line in cases_path.read_text(encoding="utf-8").splitlines() if line]
    if len(cases) != 400 or len(facts) != 400:
        raise ValueError("exactly 400 blind cases and 400 construction facts are required")

    case_ids = [row.get("case_id") for row in cases]
    fact_ids = [row.get("case_id") for row in facts]
    if len(set(case_ids)) != 400 or len(set(fact_ids)) != 400:
        raise ValueError("case_id values must be unique")
    if set(case_ids) != set(fact_ids):
        raise ValueError("blind cases and construction facts must have identical case_id sets")

    fact_by_id = {row["case_id"]: row for row in facts}
    labels: List[Dict[str, Any]] = []
    for case in cases:
        fact = fact_by_id[case["case_id"]]
        if fact.get("family") != case.get("family") or fact.get("variant") != case.get("variant"):
            raise ValueError("family/variant mismatch for " + case["case_id"])
        relation = fact.get("construction_relation")
        if relation not in RELATION_TO_LABEL:
            raise ValueError("invalid construction relation for " + case["case_id"])
        labels.append({
            "case_id": case["case_id"],
            "family": case["family"],
            "variant": case.get("variant"),
            "expected": RELATION_TO_LABEL[relation],
            "reason": fact["construction_rationale"],
        })

    labels.sort(key=lambda row: row["case_id"])
    payload = _jsonl_bytes(labels)
    digest = hashlib.sha256(payload).hexdigest()
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "expected_verdicts.v1.jsonl").write_bytes(payload)
    (output_dir / "expected_manifest_sha256.txt").write_text(
        digest + "  expected_verdicts.v1.jsonl\n", encoding="utf-8"
    )
    return {
        "expected_count": len(labels),
        "expected_sha256": digest,
        "label_counts": {
            label: sum(row["expected"] == label for row in labels)
            for label in ("TRUE", "FALSE", "UNKNOWN")
        },
        "verifier_execution_performed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", default="artifacts/al_mudarraa_v1")
    parser.add_argument("--output-dir", default="artifacts/al_mudarraa_v1")
    args = parser.parse_args()
    print(json.dumps(
        derive_manifest(Path(args.input_dir), Path(args.output_dir)),
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
