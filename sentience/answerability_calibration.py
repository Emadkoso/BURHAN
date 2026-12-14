"""Deterministic threshold calibration with an explicit zero-false-accept constraint."""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List


def precision_recall_curve(scores: Iterable[float], labels: Iterable[bool]) -> List[Dict[str, float]]:
    """Return thresholded precision/recall points; positive means answerable."""
    score_values = list(scores)
    label_values = list(labels)
    if len(score_values) != len(label_values) or not score_values:
        raise ValueError("scores and labels must be non-empty and have equal length")
    normalized_scores = []
    normalized_labels = []
    for score, label in zip(score_values, label_values):
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise TypeError("scores must be numeric")
        value = float(score)
        if not math.isfinite(value):
            raise ValueError("scores must be finite")
        if not isinstance(label, bool):
            raise TypeError("labels must be bool values")
        normalized_scores.append(value)
        normalized_labels.append(label)
    positives = sum(normalized_labels)
    negatives = len(normalized_labels) - positives
    if positives == 0 or negatives == 0:
        raise ValueError("calibration requires both positive and negative examples")

    thresholds = sorted(set(normalized_scores) | {math.nextafter(max(normalized_scores), math.inf)}, reverse=True)
    curve = []
    for threshold in thresholds:
        tp = sum(1 for score, label in zip(normalized_scores, normalized_labels)
                 if score >= threshold and label)
        fp = sum(1 for score, label in zip(normalized_scores, normalized_labels)
                 if score >= threshold and not label)
        predicted_positive = tp + fp
        curve.append({
            "threshold": threshold,
            "true_positives": float(tp),
            "false_positives": float(fp),
            "precision": tp / predicted_positive if predicted_positive else 1.0,
            "recall": tp / positives,
            "false_accept_rate": fp / negatives,
        })
    return curve


def calibrate_zero_false_accept_threshold(scores: Iterable[float], labels: Iterable[bool], minimum_recall: float = 0.85) -> Dict[str, Any]:
    """Choose the highest-recall threshold among points with exactly zero FP.

    The returned passed flag is false when zero false accepts and the required
    recall cannot both be achieved. The caller must record whether the input
    set is independent validation or a sequestered blind holdout.
    """
    if (isinstance(minimum_recall, bool)
            or not isinstance(minimum_recall, (int, float))
            or not math.isfinite(float(minimum_recall))
            or not 0.0 <= float(minimum_recall) <= 1.0):
        raise ValueError("minimum_recall must be between 0 and 1")
    score_values = list(scores)
    label_values = list(labels)
    curve = precision_recall_curve(score_values, label_values)
    safe_points = [point for point in curve if point["false_positives"] == 0.0]
    selected = max(safe_points, key=lambda point: (point["recall"], point["threshold"]))
    return {
        "threshold": selected["threshold"],
        "precision": selected["precision"],
        "recall": selected["recall"],
        "false_accept_rate": selected["false_accept_rate"],
        "false_positives": int(selected["false_positives"]),
        "positive_examples": sum(1 for label in label_values if label),
        "negative_examples": sum(1 for label in label_values if not label),
        "minimum_recall": float(minimum_recall),
        "passed": selected["false_positives"] == 0.0 and selected["recall"] >= float(minimum_recall),
        "curve": curve,
    }
