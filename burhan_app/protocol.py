"""Deterministic complement discovery and pairing evaluation."""

import math
from collections.abc import Mapping
from typing import Optional

from .models import ComponentSpec, PairingDecision


def _finite_number(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


def clip_unit(value, low=0.0, high=1.0):
    """Convert a finite numeric value to [0, 1], safely handling bad bounds."""
    number = _finite_number(value, "value")
    lower = _finite_number(low, "low")
    upper = _finite_number(high, "high")
    if lower > upper:
        raise ValueError("low must not exceed high")
    if upper == lower:
        return 0.0
    return max(0.0, min(1.0, (number - lower) / (upper - lower)))


def same_interface(entity, candidate):
    left = entity.interface_signature.strip()
    right = candidate.interface_signature.strip()
    return bool(left and right and left == right)


def covers_failure_mode(candidate, entity):
    return bool(entity.failure_modes.intersection(candidate.covered_failure_modes))


def is_valid_complement(entity, candidate):
    if candidate.component_id == entity.component_id:
        return False
    return same_interface(entity, candidate) and covers_failure_mode(candidate, entity)


def complementarity_score(entity, candidate, *, w1=0.4, w2=0.5, w3=0.1):
    weights = tuple(
        _finite_number(value, "complementarity weight") for value in (w1, w2, w3)
    )
    if any(weight < 0 for weight in weights):
        raise ValueError("complementarity weights must be non-negative")
    if not is_valid_complement(entity, candidate):
        return 0.0
    interface_overlap = 1.0 if same_interface(entity, candidate) else 0.0
    covered = entity.failure_modes.intersection(candidate.covered_failure_modes)
    failure_coverage = (
        len(covered) / len(entity.failure_modes) if entity.failure_modes else 0.0
    )
    redundant = entity.failure_modes.intersection(candidate.failure_modes)
    redundancy_penalty = (
        len(redundant) / len(entity.failure_modes) if entity.failure_modes else 0.0
    )
    return (
        weights[0] * interface_overlap
        + weights[1] * failure_coverage
        - weights[2] * redundancy_penalty
    )


def discover_complement(entity, candidate_pool) -> Optional[ComponentSpec]:
    """Choose the highest score; ties resolve by lexicographically smallest ID."""
    candidates = sorted(candidate_pool, key=lambda candidate: candidate.component_id)
    best = None
    best_score = None
    for candidate in candidates:
        if not is_valid_complement(entity, candidate):
            continue
        score = complementarity_score(entity, candidate)
        if best is None or score > best_score:
            best, best_score = candidate, score
    return best


def compute_generativity(
    stability_gain, novelty_produced, imbalance_cost,
    *, w_s=0.6, w_n=0.4, epsilon=1e-6
):
    norm_s = clip_unit(stability_gain)
    norm_n = clip_unit(novelty_produced)
    norm_i = clip_unit(imbalance_cost)
    weights = (
        _finite_number(w_s, "w_s"),
        _finite_number(w_n, "w_n"),
        _finite_number(epsilon, "epsilon"),
    )
    if weights[2] <= 0:
        raise ValueError("epsilon must be greater than zero")
    if weights[0] < 0 or weights[1] < 0:
        raise ValueError("generativity weights must be non-negative")
    return (weights[0] * norm_s + weights[1] * norm_n) / (
        weights[2] + norm_i
    )


def evaluate_pairing(
    entity, candidate_pool, interaction_fn, *,
    min_generativity, max_imbalance
):
    """Evaluate a pairing after validating thresholds and callback output."""
    min_generativity = _finite_number(min_generativity, "min_generativity")
    max_imbalance = _finite_number(max_imbalance, "max_imbalance")
    if min_generativity < 0:
        raise ValueError("min_generativity must be non-negative")
    if not 0.0 <= max_imbalance <= 1.0:
        raise ValueError("max_imbalance must be within [0, 1]")
    if not callable(interaction_fn):
        raise TypeError("interaction_fn must be callable")

    candidate = discover_complement(entity, candidate_pool)
    if candidate is None:
        return PairingDecision(
            "UNPAIRED_HOLD", entity.component_id, reason_codes=("NO_VALID_COMPLEMENT",)
        )

    metrics = interaction_fn(entity, candidate)
    if not isinstance(metrics, Mapping):
        raise TypeError("interaction_fn must return a mapping")
    stability = metrics.get("stability_gain", 0.0)
    novelty = metrics.get("novelty_produced", 0.0)
    imbalance = clip_unit(metrics.get("imbalance_cost", 0.0))
    generativity = compute_generativity(stability, novelty, imbalance)
    score = complementarity_score(entity, candidate)

    reasons = []
    if generativity < min_generativity:
        reasons.append("GENERATIVITY_BELOW_MINIMUM")
    if imbalance > max_imbalance:
        reasons.append("IMBALANCE_ABOVE_MAXIMUM")
    state = "IMBALANCED" if reasons else "PAIRED"
    return PairingDecision(
        state, entity.component_id, candidate.component_id, score,
        generativity, imbalance, tuple(reasons) or ("COMPLEMENT_ACCEPTED",)
    )
