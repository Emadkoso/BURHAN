#!/usr/bin/env python3
"""Run the semantic relation evaluation only after independent human review."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from sentience.universal_agent import OpenAICompatibleChatAdapter
from sentience.verification import SemanticVerdict, make_llm_semantic_checker


LABELS = [item.value for item in SemanticVerdict]


def load_reviewed_cases(path: Path):
    raw = path.read_bytes()
    records = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    if len(records) != 100:
        raise ValueError("The evaluation set must contain exactly 100 reviewed cases.")
    for record in records:
        if record.get("review_status") != "human_verified":
            raise ValueError("Evaluation blocked: every case must be marked human_verified.")
        if not str(record.get("reviewed_by", "")).strip():
            raise ValueError("Evaluation blocked: reviewed_by is required on every case.")
        if not str(record.get("reviewed_at", "")).strip():
            raise ValueError("Evaluation blocked: reviewed_at is required on every case.")
        if record.get("expected_verdict") not in LABELS:
            raise ValueError("Evaluation set contains an unsupported expected verdict.")
        if not record.get("claim") or not record.get("quote"):
            raise ValueError("Every case must include a claim and quote.")
    return raw, records


def metrics(records, predictions):
    matrix = {actual: {predicted: 0 for predicted in LABELS} for actual in LABELS}
    for record, predicted in zip(records, predictions):
        matrix[record["expected_verdict"]][predicted] += 1
    per_class = {}
    f1_values = []
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[actual][label] for actual in LABELS if actual != label)
        fn = sum(matrix[label][predicted] for predicted in LABELS if predicted != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1}
        f1_values.append(f1)
    non_supports = sum(1 for r in records if r["expected_verdict"] != "SUPPORTS")
    false_supports = sum(
        1 for r, p in zip(records, predictions)
        if r["expected_verdict"] != "SUPPORTS" and p == "SUPPORTS"
    )
    return {
        "confusion_matrix": matrix,
        "per_class": per_class,
        "accuracy": sum(
            1 for r, p in zip(records, predictions) if r["expected_verdict"] == p
        ) / len(records),
        "macro_f1": sum(f1_values) / len(f1_values),
        "false_support_rate_on_non_supporting_cases": (
            false_supports / non_supports if non_supports else 0.0
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="eval/semantic_verification_v1.jsonl")
    parser.add_argument("--output", default="semantic-verification-results.json")
    args = parser.parse_args()

    dataset_path = Path(args.dataset)
    raw, records = load_reviewed_cases(dataset_path)

    required = [
        "SENTIENCE_SEMANTIC_API_KEY",
        "SENTIENCE_SEMANTIC_BASE_URL",
        "SENTIENCE_SEMANTIC_MODEL",
    ]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise SystemExit("Missing semantic verifier environment: " + ", ".join(missing))

    model = OpenAICompatibleChatAdapter(
        base_url=os.environ["SENTIENCE_SEMANTIC_BASE_URL"],
        model=os.environ["SENTIENCE_SEMANTIC_MODEL"],
        api_key=os.environ["SENTIENCE_SEMANTIC_API_KEY"],
        timeout=60.0,
        max_response_bytes=8192,
    )
    checker = make_llm_semantic_checker(model)
    predictions = []
    for record in records:
        predictions.append(
            checker(record["claim"], record["quote"]).value
        )

    report = {
        "evaluation": "semantic-claim-evidence-relation",
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "case_count": len(records),
        "review_status": "human_verified",
        "reviewers": sorted({record["reviewed_by"] for record in records}),
        "provider": os.getenv("SENTIENCE_SEMANTIC_PROVIDER", "openai-compatible"),
        "model": os.environ["SENTIENCE_SEMANTIC_MODEL"],
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "prompt_version": "semantic-relation-v1",
        "metrics": metrics(records, predictions),
        "predictions": [
            {"id": record["id"], "expected": record["expected_verdict"], "predicted": prediction}
            for record, prediction in zip(records, predictions)
        ],
        "limitations": [
            "Measures claim-quote relation classification, not source authenticity.",
            "Does not establish objective truth.",
            "Results are specific to the named provider, model, prompt, and dataset hash.",
            "A separate blind holdout is required for an unbiased final estimate.",
        ],
    }
    Path(args.output).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["metrics"], ensure_ascii=False, indent=2))
    print("Report written to", args.output)


if __name__ == "__main__":
    main()
