"""Reproducible synthetic Week 5 evaluation for the Truth Verifier.

This is a discrimination experiment, not a production-accuracy benchmark.
Ground-truth labels are generated independently from verifier outputs and are
never passed to a verifier. The input JSONL is the reproducible dataset;
results JSONL and metrics are separate outputs.

Frozen generator seed: 20261218
Cohorts per domain: balanced 50/50 and synthetic 70/30 (100 cases each).
Robot conflict rate: 20% within each cohort, selected by the frozen RNG.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

from sentience.truth import (
    AgentTruthVerifier,
    Claim,
    Evidence,
    EvidenceBundle,
    NPCTruthVerifier,
    RobotTruthVerifier,
    TruthVerdict,
)

SEED = 20261218
# These are evidence-confidence floors, not calibrated claim-probability cutoffs.
THRESHOLDS: Tuple[Tuple[str, float], ...] = (
    ("confidence_floor_0.65", 0.65),
    ("confidence_floor_0.75", 0.75),
    ("confidence_floor_0.85", 0.85),
)
DOMAINS = ("npc", "agent", "robot")
COHORTS = ("balanced_50_50", "prevalence_70_30")
ROBOT_CONFLICT_RATE = 0.20
CONFIDENCE_LEVELS = (0.65, 0.68, 0.75, 0.78, 0.80, 0.82, 0.84, 0.85, 0.86, 0.88, 0.90, 0.91, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97, 0.98, 0.99)


def _labels(rng: random.Random, cohort: str) -> List[str]:
    if cohort == "balanced_50_50":
        values = ["TRUE"] * 200 + ["FALSE"] * 200
    elif cohort == "prevalence_70_30":
        values = ["TRUE"] * 70 + ["FALSE"] * 30
    else:
        raise ValueError("unknown cohort: %s" % cohort)
    rng.shuffle(values)
    return values


def _observation(
    observation_id: str,
    source_id: str,
    sequence: int,
    content_type: str,
    content: Mapping[str, Any],
    confidence: float,
    source_kind: str,
) -> Dict[str, Any]:
    return {
        "observation_id": observation_id,
        "source_id": source_id,
        "source_kind": source_kind,
        "observed_sequence": sequence,
        "content_type": content_type,
        "content": content,
        "declared_confidence": confidence,
    }


def generate_cases(seed: int = SEED) -> List[Dict[str, Any]]:
    """Generate fixed-size cases; labels are determined before verifier calls."""
    rng = random.Random(seed)
    cases: List[Dict[str, Any]] = []
    for domain in DOMAINS:
        for cohort in COHORTS:
            labels = _labels(rng, cohort)
            case_count = len(labels)
            conflict_indices = set()
            if domain == "robot":
                conflict_indices = set(rng.sample(range(case_count), int(case_count * ROBOT_CONFLICT_RATE)))
            adapter_error_indices = set(rng.sample(range(case_count), max(1, int(case_count * 0.05))))
            for index, label in enumerate(labels):
                case_id = "%s-%s-%03d" % (domain, cohort, index + 1)
                confidence = rng.choice(CONFIDENCE_LEVELS)
                adapter_error = index in adapter_error_indices
                claim: Dict[str, Any]
                observations: List[Dict[str, Any]]
                if domain == "npc":
                    claim = {
                        "claim_type": "cell_state",
                        "content": {"cell": [2, 3], "state": "empty"},
                        "source_id": "synthetic-claim-author",
                    }
                    observed_state = "empty" if label == "TRUE" else "wall"
                    observations = [
                        _observation(
                            case_id + "-obs-1",
                            "synthetic-npc-sensor",
                            1,
                            "npc.unknown.v1" if adapter_error else "visible_cells.v1",
                            ({"unexpected": [{"cell": [2, 3], "state": observed_state}]} if adapter_error
                             else {"visible_cells": [{"cell": [2, 3], "state": observed_state}]}),
                            confidence,
                            "SENSOR",
                        )
                    ]
                elif domain == "agent":
                    claim = {
                        "claim_type": "file_content",
                        "content": {"file": "sample.txt", "content": "expected-value"},
                        "source_id": "synthetic-claim-author",
                    }
                    observed_content = "expected-value" if label == "TRUE" else "different-value"
                    observations = [
                        _observation(
                            case_id + "-obs-1",
                            "synthetic-tool",
                            1,
                            "tool_result.v1",
                            {"file": "sample.txt", "content": observed_content},
                            confidence,
                            "SENSOR" if adapter_error else "TOOL",
                        )
                    ]
                else:
                    claim = {
                        "claim_type": "cell_state",
                        "content": {"cell": [4, 7], "state": "obstacle"},
                        "source_id": "synthetic-claim-author",
                    }
                    observed_state = "obstacle" if label == "TRUE" else "empty"
                    second_state = (
                        ("empty" if observed_state == "obstacle" else "obstacle")
                        if index in conflict_indices
                        else observed_state
                    )
                    observations = [
                        _observation(
                            case_id + "-lidar",
                            "synthetic-lidar",
                            1,
                            "robot.imu.v1" if adapter_error else "robot.cell_reading.v1",
                            {"cell": [4, 7], "state": observed_state},
                            rng.choice(CONFIDENCE_LEVELS),
                            "SENSOR",
                        ),
                        _observation(
                            case_id + "-camera",
                            "synthetic-camera",
                            2,
                            "robot.cell_reading.v1",
                            {"cell": [4, 7], "state": second_state},
                            rng.choice(CONFIDENCE_LEVELS),
                            "SENSOR",
                        ),
                    ]
                cases.append({
                    "case_id": case_id,
                    "domain": domain,
                    "cohort": cohort,
                    "ground_truth": label,
                    "claim": claim,
                    "evidence": observations,
                    "generator_seed": seed,
                    "robot_conflict": bool(domain == "robot" and index in conflict_indices),
                    "adapter_error": adapter_error,
                })
    return cases


def _verifier_for(domain: str, threshold: float):
    classes = {
        "npc": NPCTruthVerifier,
        "agent": AgentTruthVerifier,
        "robot": RobotTruthVerifier,
    }
    verifier = classes[domain]()
    # Evaluation-only instance override; shared ABC and runtime defaults stay unchanged.
    verifier.TRUE_THRESHOLD = threshold
    return verifier


def _evaluate_case(case: Mapping[str, Any], threshold: float) -> str:
    domain = str(case["domain"])
    raw_claim = case["claim"]
    claim = Claim(raw_claim["content"], raw_claim["claim_type"], raw_claim["source_id"])
    evidence = [Evidence(item) for item in case["evidence"]]
    bundle = EvidenceBundle(evidence, domain=domain, adapter_id="week5-synthetic-adapter")
    verdict = _verifier_for(domain, threshold).verify(claim, bundle)
    return verdict.value


def _wilson_interval(successes: int, total: int, z: float = 1.959963984540054):
    """Two-sided 95% Wilson score interval for a binomial proportion."""
    if total <= 0:
        return None
    p = successes / total
    z2 = z * z
    denominator = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denominator
    margin = (z * sqrt((p * (1.0 - p) / total) + z2 / (4.0 * total * total))) / denominator
    return [max(0.0, center - margin), min(1.0, center + margin)]


def _metrics(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    tp = fp = tn = fn = 0
    unknown_positive = unknown_negative = 0
    for row in rows:
        truth, verdict = row["ground_truth"], row["verdict"]
        if truth == "TRUE":
            if verdict == "TRUE": tp += 1
            elif verdict == "FALSE": fn += 1
            else: unknown_positive += 1
        else:
            if verdict == "TRUE": fp += 1
            elif verdict == "FALSE": tn += 1
            else: unknown_negative += 1
    positives = tp + fn + unknown_positive
    negatives = fp + tn + unknown_negative
    decided = tp + fp + tn + fn
    total = positives + negatives
    values = {
        "coverage": (decided, total),
        "precision_on_decided": (tp + tn, decided),
        "tpr": (tp, positives),
        "fnr": (fn, positives),
        "fpr": (fp, negatives),
        "tnr": (tn, negatives),
        "unknown_rate": (unknown_positive + unknown_negative, total),
        "unknown_positive_rate": (unknown_positive, positives),
        "unknown_negative_rate": (unknown_negative, negatives),
    }
    result = {
        "n": total, "positive_n": positives, "negative_n": negatives,
        "decided_n": decided, "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "unknown_positive": unknown_positive, "unknown_negative": unknown_negative,
    }
    for name, pair in values.items():
        numerator, denominator = pair
        result[name] = numerator / denominator if denominator else None
        result[name + "_wilson_95"] = _wilson_interval(numerator, denominator)
    return result


def _taxonomy(case: Mapping[str, Any], threshold: float, verdict: str) -> List[str]:
    tags: List[str] = []
    if case.get("adapter_error"):
        tags.append("adapter_error")
    confidences = [float(item.get("declared_confidence", -1.0)) for item in case["evidence"]]
    if any(abs(value - threshold) < 1e-12 for value in confidences):
        tags.append("threshold_boundary")
    if any(value < threshold for value in confidences) and verdict == "UNKNOWN":
        tags.append("weak_evidence")
    if case.get("robot_conflict"):
        tags.append("unknown_correct" if verdict == "UNKNOWN" else "missed_contradiction")
    elif verdict == "UNKNOWN" and (case.get("adapter_error") or any(v < threshold for v in confidences)):
        tags.append("unknown_correct")
    return tags


def _jsonl_bytes(rows: Iterable[Mapping[str, Any]]) -> bytes:
    text = "".join(
        json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
        for row in rows
    )
    return text.encode("utf-8")


def _write_svg(path: Path, metrics: Mapping[str, Mapping[str, Any]]) -> None:
    """Write a dependency-free coverage-versus-precision threshold plot."""
    width, height = 720, 460
    left, top, plot_w, plot_h = 90, 55, 560, 320
    points = []
    for label, _threshold in THRESHOLDS:
        item = metrics[label]
        coverage = float(item["coverage"])
        precision = item["precision_on_decided"]
        if precision is None:
            continue
        x = left + coverage * plot_w
        y = top + (1.0 - float(precision)) * plot_h
        points.append((x, y, label))
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (width, height, width, height),
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="360" y="28" text-anchor="middle" font-family="sans-serif" font-size="18">Coverage vs precision on decided cases</text>',
        '<path d="M %d %d V %d H %d" fill="none" stroke="black"/>' % (left, top, top + plot_h, left + plot_w),
    ]
    for tick in range(0, 101, 20):
        x = left + tick / 100.0 * plot_w
        y = top + (1.0 - tick / 100.0) * plot_h
        parts.append('<path d="M %.1f %.1f h 5" stroke="black"/>' % (x, top + plot_h))
        parts.append('<text x="%.1f" y="%d" text-anchor="middle" font-family="sans-serif" font-size="11">%d%%</text>' % (x, top + plot_h + 20, tick))
        parts.append('<path d="M %d %.1f h %d" stroke="#dddddd"/>' % (left, y, plot_w))
        parts.append('<text x="%d" y="%.1f" text-anchor="end" font-family="sans-serif" font-size="11">%d%%</text>' % (left - 10, y + 4, tick))
    if points:
        poly = " ".join("%.1f,%.1f" % (x, y) for x, y, _ in points)
        parts.append('<polyline points="%s" fill="none" stroke="#2563eb" stroke-width="2"/>' % poly)
        for x, y, label in points:
            parts.append('<circle cx="%.1f" cy="%.1f" r="5" fill="#2563eb"/>' % (x, y))
            parts.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="10">%s</text>' % (x + 8, y - 8, label.replace("_", " ")))
    parts.extend([
        '<text x="370" y="435" text-anchor="middle" font-family="sans-serif" font-size="13">Coverage</text>',
        '<text x="18" y="215" transform="rotate(-90 18 215)" text-anchor="middle" font-family="sans-serif" font-size="13">Precision on decided</text>',
        '</svg>',
    ])
    path.write_text("\n".join(parts), encoding="utf-8")


def run(output_dir: Path, seed: int = SEED) -> Dict[str, Any]:
    cases = generate_cases(seed)
    if len(cases) != 1500:
        raise AssertionError("expected 1500 cases, got %d" % len(cases))
    for domain in DOMAINS:
        for cohort in COHORTS:
            subset = [c for c in cases if c["domain"] == domain and c["cohort"] == cohort]
            expected_true = 200 if cohort == "balanced_50_50" else 70
            expected_false = 400 - expected_true if cohort == "balanced_50_50" else 30
            expected_n = 400 if cohort == "balanced_50_50" else 100
            if len(subset) != expected_n:
                raise AssertionError("wrong case count for %s/%s" % (domain, cohort))
            if sum(c["ground_truth"] == "TRUE" for c in subset) != expected_true:
                raise AssertionError("wrong TRUE balance for %s/%s" % (domain, cohort))
            if sum(c["ground_truth"] == "FALSE" for c in subset) != expected_false:
                raise AssertionError("wrong FALSE balance for %s/%s" % (domain, cohort))
            if domain == "robot" and sum(c["robot_conflict"] for c in subset) != int(expected_n * ROBOT_CONFLICT_RATE):
                raise AssertionError("robot conflict rate must be exactly 20%%")
            if sum(c["adapter_error"] for c in subset) != max(1, int(expected_n * 0.05)):
                raise AssertionError("adapter-error injection rate must be exactly 5%%")
    output_dir.mkdir(parents=True, exist_ok=True)
    dataset_bytes = _jsonl_bytes(cases)
    dataset_hash = hashlib.sha256(dataset_bytes).hexdigest()
    (output_dir / "week5_cases.jsonl").write_bytes(dataset_bytes)

    result_rows: List[Dict[str, Any]] = []
    for case in cases:
        for threshold_name, threshold in THRESHOLDS:
            verdict = _evaluate_case(case, threshold)
            result_rows.append({
                "case_id": case["case_id"],
                "domain": case["domain"],
                "cohort": case["cohort"],
                "ground_truth": case["ground_truth"],
                "threshold": threshold_name,
                "threshold_value": threshold,
                "verdict": verdict,
                "robot_conflict": case["robot_conflict"],
                "adapter_error": case["adapter_error"],
                "taxonomy": _taxonomy(case, threshold, verdict),
            })
    (output_dir / "week5_results.jsonl").write_bytes(_jsonl_bytes(result_rows))

    grouped: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
    for row in result_rows:
        grouped[(row["domain"], row["cohort"], row["threshold"])].append(row)
    report: Dict[str, Any] = {
        "experiment": "Week 5 synthetic discrimination evaluation",
        "seed": seed,
        "dataset_sha256": dataset_hash,
        "case_count": len(cases),
        "cases_per_domain": 500,
        "balanced_cases_per_domain": 400,
        "prevalence_cases_per_domain": 100,
        "balanced_class_counts": {"TRUE": 200, "FALSE": 200},
        "prevalence_class_counts": {"TRUE": 70, "FALSE": 30},
        "thresholds": [{"name": n, "value": v} for n, v in THRESHOLDS],
        "robot_conflict_rate_per_cohort": ROBOT_CONFLICT_RATE,
        "threshold_semantics": "minimum per-observation declared_confidence; not calibrated claim probability and no separate TRUE/FALSE probability thresholds",
        "blind_review": "not performed; requires an independent reviewer",
        "confidence_interval_method": "two-sided 95% Wilson score interval",
        "acceptance_interpretation": "point-estimate gates are descriptive; Wilson bounds are reported separately",
        "threshold_tradeoff": "highest mean coverage among thresholds passing all per-domain point-estimate gates; prioritizes usability subject to precision and FPR",
        "failure_taxonomy_definitions": {
            "weak_evidence": "UNKNOWN with evidence below the tested confidence floor",
            "missed_contradiction": "robot conflict case receiving a determinate verdict",
            "adapter_error": "deliberately injected domain-incompatible observation",
            "threshold_boundary": "evidence confidence exactly equals the tested floor",
            "unknown_correct": "UNKNOWN on robot conflict, weak evidence, or adapter-error case; abstention is not TRUE/FALSE correctness",
        },
        "taxonomy_counts": {},
        "metrics": {},
    }
    for domain in DOMAINS:
        report["metrics"][domain] = {}
        for cohort in COHORTS:
            report["metrics"][domain][cohort] = {}
            for threshold_name, _ in THRESHOLDS:
                report["metrics"][domain][cohort][threshold_name] = _metrics(
                    grouped[(domain, cohort, threshold_name)]
                )

    # Acceptance gates apply to the predeclared balanced discrimination cohort
    # at the baseline threshold. Sensitivity thresholds are reported separately.
    baseline = "confidence_floor_0.75"
    gates = {}
    for domain in DOMAINS:
        m = report["metrics"][domain]["balanced_50_50"][baseline]
        coverage_ci = m["coverage_wilson_95"]
        precision_ci = m["precision_on_decided_wilson_95"]
        fpr_ci = m["fpr_wilson_95"]
        gates[domain] = {
            "coverage_point_estimate_pass": m["coverage"] >= 0.60,
            "precision_point_estimate_pass": m["precision_on_decided"] is not None and m["precision_on_decided"] >= 0.80,
            "fpr_point_estimate_pass": m["fpr"] is not None and m["fpr"] <= 0.10,
            "coverage_95pct_lower_bound_pass": coverage_ci is not None and coverage_ci[0] >= 0.60,
            "precision_95pct_lower_bound_pass": precision_ci is not None and precision_ci[0] >= 0.80,
            "fpr_95pct_upper_bound_pass": fpr_ci is not None and fpr_ci[1] <= 0.10,
        }
        gates[domain]["point_estimate_pass"] = all(gates[domain][k] for k in (
            "coverage_point_estimate_pass", "precision_point_estimate_pass", "fpr_point_estimate_pass"
        ))
        gates[domain]["confidence_bound_pass"] = all(gates[domain][k] for k in (
            "coverage_95pct_lower_bound_pass", "precision_95pct_lower_bound_pass", "fpr_95pct_upper_bound_pass"
        ))
        gates[domain]["pass"] = gates[domain]["point_estimate_pass"]
    report["acceptance_gates_balanced_baseline"] = gates
    for domain in DOMAINS:
        report["taxonomy_counts"][domain] = {}
        for cohort in COHORTS:
            for threshold_name, _ in THRESHOLDS:
                tags = Counter(tag for row in grouped[(domain, cohort, threshold_name)] for tag in row["taxonomy"])
                report["taxonomy_counts"][domain][cohort + "/" + threshold_name] = dict(sorted(tags.items()))

    eligible = []
    for threshold_name, threshold_value in THRESHOLDS:
        domain_metrics = [
            report["metrics"][d]["balanced_50_50"][threshold_name] for d in DOMAINS
        ]
        if all(
            m["coverage"] >= 0.60
            and m["precision_on_decided"] is not None
            and m["precision_on_decided"] >= 0.80
            and m["fpr"] is not None
            and m["fpr"] <= 0.10
            for m in domain_metrics
        ):
            eligible.append((
                sum(m["coverage"] for m in domain_metrics) / len(domain_metrics),
                threshold_name,
                threshold_value,
            ))
    report["week6_threshold_recommendation"] = (
        {"name": max(eligible)[1], "value": max(eligible)[2],
         "selection_rule": "highest mean balanced-cohort coverage among thresholds passing all three domain point-estimate gates; prioritizes usability rather than maximum conservatism"}
        if eligible else
        {"name": None, "value": None,
         "selection_rule": "no tested threshold passed all three domain point-estimate gates; review design before Week 6"}
    )
    (output_dir / "week5_metrics.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    # Aggregate balanced-cohort curve; per-domain points remain in metrics JSON.
    aggregate_curve = {}
    for threshold_name, _ in THRESHOLDS:
        ms = [report["metrics"][d]["balanced_50_50"][threshold_name] for d in DOMAINS]
        decided = sum(m["n"] * m["coverage"] for m in ms)
        correct = sum((m["precision_on_decided"] or 0.0) * m["n"] * m["coverage"] for m in ms)
        aggregate_curve[threshold_name] = {
            "coverage": sum(m["coverage"] for m in ms) / 3.0,
            "precision_on_decided": (correct / decided) if decided else None,
        }
    _write_svg(output_dir / "coverage_precision.svg", aggregate_curve)
    (output_dir / "dataset_sha256.txt").write_text(dataset_hash + "  week5_cases.jsonl\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="artifacts/truth_week5")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--enforce-gates", action="store_true", help="exit nonzero unless all balanced-cohort baseline gates pass")
    args = parser.parse_args()
    report = run(Path(args.output_dir), args.seed)
    print(json.dumps({
        "case_count": report["case_count"],
        "dataset_sha256": report["dataset_sha256"],
        "acceptance_gates_balanced_baseline": report["acceptance_gates_balanced_baseline"],
        "week6_threshold_recommendation": report["week6_threshold_recommendation"],
    }, indent=2, sort_keys=True))
    if args.enforce_gates and not all(v["pass"] for v in report["acceptance_gates_balanced_baseline"].values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
