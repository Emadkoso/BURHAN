"""Choose informative candidate measurements to distinguish fitted laws.

This module ranks supplied candidate observations by disagreement among
already-fitted predictive models. It does not infer interventions or causality.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Dict, Mapping, Sequence, Tuple

from .discovery import DiscoveredLaw


@dataclass(frozen=True)
class ExperimentRecommendation:
    """A candidate input row and each model's prediction for its target."""

    candidate: Dict[str, float]
    predictions: Tuple[float, ...]
    disagreement_variance: float
    model_count: int


def select_discriminating_experiment(
    models: Sequence[DiscoveredLaw],
    candidate_rows: Sequence[Mapping[str, float]],
) -> ExperimentRecommendation:
    """Return the candidate with greatest population variance in predictions.

    All models must predict the same target and accept the same input columns.
    Candidate rows are treated as possible measurements supplied by the caller;
    this function does not claim they are feasible or causal interventions.
    Ties are resolved by input order for reproducibility.
    """
    if len(models) < 2:
        raise ValueError("at least two competing models are required")
    if not candidate_rows:
        raise ValueError("at least one candidate row is required")

    target = models[0].target
    variables = tuple(models[0].variables)
    for index, model in enumerate(models):
        if model.target != target:
            raise ValueError("all models must predict the same target")
        if tuple(model.variables) != variables:
            raise ValueError("all models must use the same input variables")

    best = None
    for row_index, row in enumerate(candidate_rows):
        if not set(variables).issubset(row):
            raise ValueError(f"candidate {row_index} is missing required variables")
        candidate = {name: float(row[name]) for name in variables}
        if not all(isfinite(value) for value in candidate.values()):
            raise ValueError(f"candidate {row_index} contains a non-finite value")

        predictions = tuple(float(model.predict_one(candidate)) for model in models)
        if not all(isfinite(value) for value in predictions):
            raise ValueError(f"model prediction for candidate {row_index} is non-finite")
        mean = sum(predictions) / len(predictions)
        variance = sum((value - mean) ** 2 for value in predictions) / len(predictions)
        if best is None or variance > best[0]:
            best = (variance, row_index, candidate, predictions)

    assert best is not None
    return ExperimentRecommendation(
        candidate=best[2],
        predictions=best[3],
        disagreement_variance=best[0],
        model_count=len(models),
    )
