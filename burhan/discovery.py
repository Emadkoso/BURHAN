"""Bounded, dependency-free symbolic law discovery for numeric tabular systems.

This is a polynomial-discovery baseline, not a universal scientific
discovery system. It fits candidate relations on training rows and reports
performance on untouched holdout rows.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations_with_replacement
from hashlib import sha256
import json
from math import isfinite, log, sqrt
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


@dataclass(frozen=True)
class LawTerm:
    """A monomial such as x, x^2, or x*y."""

    powers: Tuple[Tuple[str, int], ...]

    @property
    def label(self) -> str:
        parts = []
        for name, power in self.powers:
            parts.append(name if power == 1 else f"{name}^{power}")
        return "*".join(parts) or "1"

    def evaluate(self, row: Mapping[str, float]) -> float:
        value = 1.0
        for name, power in self.powers:
            value *= float(row[name]) ** power
        return value


@dataclass(frozen=True)
class DiscoveredLaw:
    target: str
    variables: Tuple[str, ...]
    terms: Tuple[LawTerm, ...]
    coefficients: Tuple[float, ...]
    train_mse: float
    test_mse: float
    baseline_test_mse: float
    test_r2: float
    train_rows: int
    test_rows: int
    validated: bool
    expression: str
    fit_method: str = "ols"

    def predict_one(self, row: Mapping[str, float]) -> float:
        value = self.coefficients[0]
        for coefficient, term in zip(self.coefficients[1:], self.terms):
            value += coefficient * term.evaluate(row)
        return value

    def predict(self, rows: Iterable[Mapping[str, float]]) -> List[float]:
        return [self.predict_one(row) for row in rows]


def _fit(rows: Sequence[Mapping[str, float]], target: str,
         terms: Sequence[LawTerm],
         weights: Optional[Sequence[float]] = None) -> Optional[Tuple[float, ...]]:
    """Fit (optionally weighted) least squares with scaled, re-orthogonalized MGS QR."""
    if weights is not None and len(weights) != len(rows):
        raise ValueError("weights must match the number of rows")
    row_scales = [sqrt(max(0.0, float(weight))) for weight in weights] if weights is not None else [1.0] * len(rows)
    raw_columns = [[scale for scale in row_scales]]
    raw_columns.extend([[term.evaluate(row) * scale for row, scale in zip(rows, row_scales)] for term in terms])
    width = len(raw_columns)
    scales = [sqrt(sum(value * value for value in column)) for column in raw_columns]
    if any(not isfinite(scale) or scale <= 1e-15 for scale in scales):
        return None
    columns = [[value / scale for value in column]
               for column, scale in zip(raw_columns, scales)]
    q_columns: List[List[float]] = []
    r = [[0.0] * width for _ in range(width)]
    for j, source in enumerate(columns):
        vector = list(source)
        for _ in range(2):
            for i, basis in enumerate(q_columns):
                projection = sum(a * b for a, b in zip(basis, vector))
                r[i][j] += projection
                vector = [value - projection * base
                          for value, base in zip(vector, basis)]
        norm = sqrt(sum(value * value for value in vector))
        if not isfinite(norm) or norm <= 1e-11:
            return None
        r[j][j] = norm
        q_columns.append([value / norm for value in vector])
    y = [float(row[target]) * scale for row, scale in zip(rows, row_scales)]
    qty = [sum(a * b for a, b in zip(column, y)) for column in q_columns]
    scaled_solution = [0.0] * width
    for i in range(width - 1, -1, -1):
        remainder = qty[i] - sum(r[i][j] * scaled_solution[j]
                                 for j in range(i + 1, width))
        if abs(r[i][i]) <= 1e-11:
            return None
        scaled_solution[i] = remainder / r[i][i]
    solution = [value / scale
                for value, scale in zip(scaled_solution, scales)]
    if not all(isfinite(value) for value in solution):
        return None
    return tuple(solution)


def _median(values: Sequence[float]) -> float:
    ordered = sorted(float(value) for value in values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def _residuals(rows: Sequence[Mapping[str, float]], target: str,
               terms: Sequence[LawTerm],
               coefficients: Sequence[float]) -> List[float]:
    residuals = []
    for row in rows:
        prediction = coefficients[0]
        for coefficient, term in zip(coefficients[1:], terms):
            prediction += coefficient * term.evaluate(row)
        residuals.append(float(row[target]) - prediction)
    return residuals


def _robust_scale(residuals: Sequence[float]) -> float:
    center = _median(residuals)
    return 1.4826 * _median([abs(value - center) for value in residuals])


def _huber_loss_mse(rows: Sequence[Mapping[str, float]], target: str,
                    terms: Sequence[LawTerm],
                    coefficients: Sequence[float], delta: float) -> float:
    residuals = _residuals(rows, target, terms, coefficients)
    scale = _robust_scale(residuals)
    if scale <= 1e-12:
        return sum(value * value for value in residuals) / max(1, len(residuals))
    cutoff = delta * scale
    losses = []
    for residual in residuals:
        magnitude = abs(residual)
        losses.append(0.5 * magnitude * magnitude if magnitude <= cutoff
                      else cutoff * (magnitude - 0.5 * cutoff))
    return 2.0 * sum(losses) / max(1, len(losses))


def _fit_huber(rows: Sequence[Mapping[str, float]], target: str,
               terms: Sequence[LawTerm], delta: float = 1.345,
               max_iterations: int = 50) -> Optional[Tuple[float, ...]]:
    """Huber IRLS fit; robust scale is estimated from residual MAD."""
    coefficients = _fit(rows, target, terms)
    if coefficients is None:
        return None
    for _ in range(max_iterations):
        residuals = _residuals(rows, target, terms, coefficients)
        scale = _robust_scale(residuals)
        if scale <= 1e-12:
            break
        cutoff = delta * scale
        weights = [1.0 if abs(value) <= cutoff else cutoff / abs(value)
                   for value in residuals]
        updated = _fit(rows, target, terms, weights)
        if updated is None:
            break
        difference = max(abs(a - b) for a, b in zip(updated, coefficients))
        magnitude = max(1.0, max(abs(value) for value in coefficients))
        coefficients = updated
        if difference <= 1e-10 * magnitude:
            break
    return coefficients


def _stable_partition(rows: Sequence[Mapping[str, float]],
                      modulus: int) -> Tuple[List[Mapping[str, float]],
                                             List[Mapping[str, float]]]:
    """Order-independent deterministic holdout partition."""
    ranked = []
    for row in rows:
        canonical = json.dumps(dict(sorted(row.items())), sort_keys=True,
                               separators=(",", ":"), allow_nan=False)
        ranked.append((sha256(canonical.encode("utf-8")).hexdigest(), row))
    ranked.sort(key=lambda item: item[0])
    train, test = [], []
    for index, (_, row) in enumerate(ranked):
        (test if index % modulus == 0 else train).append(row)
    return train, test


def _mse(rows: Sequence[Mapping[str, float]], target: str,
         terms: Sequence[LawTerm], coefficients: Sequence[float]) -> float:
    errors = []
    for row in rows:
        prediction = coefficients[0]
        for coefficient, term in zip(coefficients[1:], terms):
            prediction += coefficient * term.evaluate(row)
        errors.append((prediction - float(row[target])) ** 2)
    return sum(errors) / max(1, len(errors))


def _bic(mse: float, row_count: int, parameter_count: int) -> float:
    return row_count * log(max(mse, 1e-24)) + parameter_count * log(max(row_count, 2))


class SymbolicLawDiscovery:
    """Discover compact polynomial relations and validate on held-out rows."""

    def __init__(self, max_degree: int = 2, max_terms: int = 4,
                 min_test_r2: float = 0.90, holdout_modulus: int = 5,
                 fit_method: str = "ols", huber_delta: float = 1.345,
                 huber_max_iterations: int = 50) -> None:
        if max_degree not in (1, 2, 3):
            raise ValueError("max_degree must be 1, 2, or 3")
        if max_terms < 1 or max_terms > 12:
            raise ValueError("max_terms must be between 1 and 12")
        if not 0.0 <= min_test_r2 <= 1.0:
            raise ValueError("min_test_r2 must be between 0 and 1")
        if holdout_modulus < 3:
            raise ValueError("holdout_modulus must be at least 3")
        self.max_degree = max_degree
        self.max_terms = max_terms
        self.min_test_r2 = min_test_r2
        if fit_method not in ("ols", "huber"):
            raise ValueError("fit_method must be ols or huber")
        if not isfinite(huber_delta) or huber_delta <= 0.0:
            raise ValueError("huber_delta must be finite and positive")
        if huber_max_iterations < 1 or huber_max_iterations > 500:
            raise ValueError("huber_max_iterations must be between 1 and 500")
        self.holdout_modulus = holdout_modulus
        self.fit_method = fit_method
        self.huber_delta = huber_delta
        self.huber_max_iterations = huber_max_iterations

    def discover(self, observations: Sequence[Mapping[str, float]], target: str,
                 variables: Optional[Sequence[str]] = None) -> DiscoveredLaw:
        if len(observations) < max(12, self.holdout_modulus * 2):
            raise ValueError("at least 12 observations are required")
        if not target:
            raise ValueError("target must be a non-empty column name")
        selected = tuple(variables or sorted(k for k in observations[0] if k != target))
        if not selected or target in selected:
            raise ValueError("provide input variables distinct from target")
        if len(selected) > 8:
            raise ValueError("at most 8 input variables are supported")
        required = set(selected) | {target}
        clean: List[Dict[str, float]] = []
        for index, row in enumerate(observations):
            if not required.issubset(row):
                raise ValueError(f"observation {index} is missing required columns")
            converted = {name: float(row[name]) for name in required}
            if not all(isfinite(value) for value in converted.values()):
                raise ValueError(f"observation {index} contains a non-finite value")
            clean.append(converted)
        train, test = _stable_partition(clean, self.holdout_modulus)
        if len(train) < 8 or len(test) < 3:
            raise ValueError("not enough rows in training or holdout partition")
        candidates: List[LawTerm] = []
        for degree in range(1, self.max_degree + 1):
            for names in combinations_with_replacement(selected, degree):
                powers: Dict[str, int] = {}
                for name in names:
                    powers[name] = powers.get(name, 0) + 1
                candidates.append(LawTerm(tuple(sorted(powers.items()))))
        active: List[LawTerm] = []
        fit = _fit_huber if self.fit_method == "huber" else _fit
        coefficients = (fit(train, target, active, self.huber_delta, self.huber_max_iterations)
                        if self.fit_method == "huber" else fit(train, target, active))
        assert coefficients is not None
        train_mse = _mse(train, target, active, coefficients)
        selection_error = (_huber_loss_mse(train, target, active, coefficients, self.huber_delta)
                           if self.fit_method == "huber" else train_mse)
        current_bic = _bic(selection_error, len(train), 1)
        remaining = list(candidates)
        while remaining and len(active) < self.max_terms:
            best = None
            for candidate in remaining:
                trial_terms = active + [candidate]
                trial_coefficients = (fit(train, target, trial_terms, self.huber_delta, self.huber_max_iterations)
                                      if self.fit_method == "huber" else fit(train, target, trial_terms))
                if trial_coefficients is None:
                    continue
                trial_mse = _mse(train, target, trial_terms, trial_coefficients)
                trial_selection_error = (_huber_loss_mse(train, target, trial_terms, trial_coefficients, self.huber_delta)
                                         if self.fit_method == "huber" else trial_mse)
                score = _bic(trial_selection_error, len(train), len(trial_terms) + 1)
                if best is None or score < best[0]:
                    best = (score, candidate, trial_coefficients, trial_mse)
            if best is None or best[0] >= current_bic - 1e-9:
                break
            current_bic, chosen, coefficients, train_mse = best
            active.append(chosen)
            remaining.remove(chosen)
        test_mse = _mse(test, target, active, coefficients)
        mean_target = sum(row[target] for row in train) / len(train)
        baseline = sum((row[target] - mean_target) ** 2 for row in test) / len(test)
        test_r2 = 1.0 if baseline <= 1e-24 and test_mse <= 1e-24 else (
            1.0 - test_mse / baseline if baseline > 1e-24 else 0.0
        )
        validated = test_r2 >= self.min_test_r2
        pieces = [f"{coefficients[0]:.8g}"]
        for coefficient, term in zip(coefficients[1:], active):
            sign = "+" if coefficient >= 0 else "-"
            pieces.append(f" {sign} {abs(coefficient):.8g}*{term.label}")
        expression = f"{target} = " + "".join(pieces)
        return DiscoveredLaw(
            target=target, variables=selected, terms=tuple(active),
            coefficients=tuple(coefficients), train_mse=train_mse,
            test_mse=test_mse, baseline_test_mse=baseline, test_r2=test_r2,
            train_rows=len(train), test_rows=len(test), validated=validated,
            expression=expression, fit_method=self.fit_method,
        )
