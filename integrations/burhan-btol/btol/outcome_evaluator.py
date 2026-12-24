"""Predeclared, typed outcome comparisons."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable, Optional
import math

@dataclass(frozen=True)
class Evaluation:
    status: str
    error: Optional[float] = None
    evaluator_id: Optional[str] = None
    reason: Optional[str] = None

def evaluate_outcome(kind: str, actual: Any, predicted: Any, *,
                     categorical_loss: Optional[Callable[[Any, Any], float]] = None,
                     textual_distance: Optional[Callable[[str, str], float]] = None,
                     evaluator_id: Optional[str] = None) -> Evaluation:
    if kind == "numeric":
        if isinstance(actual, bool) or isinstance(predicted, bool) or not isinstance(actual, (int, float)) or not isinstance(predicted, (int, float)):
            return Evaluation("NOT_EVALUABLE", reason="numeric outcomes require finite numeric values")
        if not math.isfinite(float(actual)) or not math.isfinite(float(predicted)):
            return Evaluation("NOT_EVALUABLE", reason="numeric outcomes must be finite")
        return Evaluation("EVALUABLE", float(actual) - float(predicted), "numeric-difference-v1")
    if kind == "categorical":
        if categorical_loss is None or not evaluator_id:
            return Evaluation("NOT_EVALUABLE", reason="categorical evaluator is undefined")
        try:
            value = float(categorical_loss(actual, predicted))
        except Exception:
            return Evaluation("NOT_EVALUABLE", reason="categorical evaluator rejected outcome types")
        if not math.isfinite(value):
            return Evaluation("NOT_EVALUABLE", reason="categorical evaluator returned non-finite value")
        return Evaluation("EVALUABLE", value, evaluator_id)
    if kind == "textual":
        if not isinstance(actual, str) or not isinstance(predicted, str) or textual_distance is None or not evaluator_id:
            return Evaluation("NOT_EVALUABLE", reason="textual evaluator is undefined or types are incompatible")
        try:
            value = float(textual_distance(actual, predicted))
        except Exception:
            return Evaluation("NOT_EVALUABLE", reason="textual evaluator rejected outcome types")
        if not math.isfinite(value):
            return Evaluation("NOT_EVALUABLE", reason="textual evaluator returned non-finite value")
        return Evaluation("EVALUABLE", value, evaluator_id)
    return Evaluation("NOT_EVALUABLE", reason="undefined outcome type")
