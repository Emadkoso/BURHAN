"""Disagreement-based selection of informative candidate experiments.

The score ranks candidate inputs by disagreement among supplied predictive
models. It is a heuristic for choosing discriminating measurements, not a
calibrated uncertainty estimate or a causal-identification guarantee.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from math import isfinite, sqrt
from typing import Mapping, Sequence, Tuple

from burhan.discovery import DiscoveredLaw


@dataclass(frozen=True)
class ExperimentRecommendation:
    """A candidate input and the competing models' predicted target values."""

    target: str
    candidate: Tuple[Tuple[str, float], ...]
    predictions: Tuple[float, ...]
    disagreement: float

    def candidate_dict(self) -> dict:
        """Return a fresh dictionary of candidate input values."""
        return dict(self.candidate)


def _stable_spread(values: Sequence[float]) -> float:
    scale = max(abs(value) for value in values)
    if scale == 0.0:
        return 0.0
    normalized = [value / scale for value in values]
    mean = sum(normalized) / len(normalized)
    spread = sqrt(sum((value - mean) ** 2 for value in normalized) / len(normalized))
    result = scale * spread
    if not isfinite(result):
        raise ValueError("prediction disagreement exceeds finite numeric range")
    return result


def recommend_discriminating_experiments(
    models: Sequence[DiscoveredLaw],
    candidates: Sequence[Mapping[str, float]],
    top_k: int = 5,
) -> Tuple[ExperimentRecommendation, ...]:
    """Rank candidate inputs by population standard deviation of model predictions.

    All models must predict the same target from the same ordered variables.
    Candidate order does not affect ranking; ties are resolved by canonical
    candidate content hashes. At least two models are required.
    """
    if len(models) < 2:
        raise ValueError("at least two competing models are required")
    if not candidates:
        raise ValueError("at least one candidate experiment is required")
    if top_k < 1:
        raise ValueError("top_k must be positive")
    target = models[0].target
    variables = models[0].variables
    for model in models:
        if model.target != target or model.variables != variables:
            raise ValueError("all models must share the same target and ordered variables")
    ranked = []
    for candidate in candidates:
        if any(name not in candidate for name in variables):
            raise ValueError("candidate is missing one or more model variables")
        values = tuple((name, float(candidate[name])) for name in variables)
        if not all(isfinite(value) for _, value in values):
            raise ValueError("candidate values must be finite")
        normalized_candidate = dict(values)
        predictions = tuple(model.predict_one(normalized_candidate) for model in models)
        if not all(isfinite(value) for value in predictions):
            raise ValueError("model prediction is non-finite at a candidate")
        disagreement = _stable_spread(predictions)
        canonical = json.dumps(values, separators=(",", ":"), allow_nan=False)
        tie_key = sha256(canonical.encode("utf-8")).hexdigest()
        recommendation = ExperimentRecommendation(
            target=target, candidate=values, predictions=predictions,
            disagreement=disagreement,
        )
        ranked.append((disagreement, tie_key, recommendation))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return tuple(item[2] for item in ranked[:top_k])
