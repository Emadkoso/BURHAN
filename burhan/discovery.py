"""Bounded, dependency-free symbolic law discovery for numeric tabular systems.

This is a polynomial-discovery baseline, not a universal scientific
discovery system. Candidate selection is performed on training rows only;
validation uses a seeded, shuffled holdout and a QR least-squares solver.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations_with_replacement
from math import copysign, isfinite, log, sqrt
import random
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

    def predict_one(self, row: Mapping[str, float]) -> float:
        value = self.coefficients[0]
        for coefficient, term in zip(self.coefficients[1:], self.terms):
            value += coefficient * term.evaluate(row)
        return value

    def predict(self, rows: Iterable[Mapping[str, float]]) -> List[float]:
        return [self.predict_one(row) for row in rows]


def _least_squares_qr(rows: Sequence[Mapping[str, float]], target: str,
                      terms: Sequence[LawTerm]) -> Optional[Tuple[float, ...]]:
    """Solve least squares with Householder QR, avoiding normal equations.

    Returns None for rank-deficient or underdetermined designs.
    """
    design = [[1.0] + [term.evaluate(row) for term in terms] for row in rows]
    response = [float(row[target]) for row in rows]
    row_count = len(design)
    width = len(terms) + 1
    if row_count < width:
        return None

    for column in range(width):
        norm = sqrt(sum(design[row][column] ** 2
                        for row in range(column, row_count)))
        if norm <= 1e-14:
            return None
        alpha = -copysign(norm, design[column][column])
        reflector = [design[row][column] for row in range(column, row_count)]
        reflector[0] -= alpha
        denominator = sum(value * value for value in reflector)
        if denominator <= 1e-28:
            return None
        scale = 2.0 / denominator

        for j in range(column, width):
            projection = scale * sum(
                reflector[offset] * design[column + offset][j]
                for offset in range(len(reflector))
            )
            for offset, value in enumerate(reflector):
                design[column + offset][j] -= projection * value

        projection = scale * sum(
            reflector[offset] * response[column + offset]
            for offset in range(len(reflector))
        )
        for offset, value in enumerate(reflector):
            response[column + offset] -= projection * value

        design[column][column] = alpha
        for row in range(column + 1, row_count):
            design[row][column] = 0.0

    diagonal_scale = max(abs(design[i][i]) for i in range(width))
    if diagonal_scale == 0.0:
        return None
    coefficients = [0.0] * width
    for i in range(width - 1, -1, -1):
        diagonal = design[i][i]
        if abs(diagonal) <= diagonal_scale * 1e-12:
            return None
        residual = response[i] - sum(
            design[i][j] * coefficients[j] for j in range(i + 1, width)
        )
        coefficients[i] = residual / diagonal
    return tuple(coefficients)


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
    """Discover compact polynomial relations and validate on held-out rows.

    Searches a bounded polynomial basis up to degree three. A seeded shuffled
    holdout reduces dependence on input row ordering. Householder QR is used
    for least-squares fitting. A passing holdout score is empirical validation
    only; it does not establish causality or scientific truth.
    """

    def __init__(self, max_degree: int = 2, max_terms: int = 4,
                 min_test_r2: float = 0.90, holdout_modulus: int = 5,
                 split_seed: int = 1729) -> None:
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
        self.holdout_modulus = holdout_modulus
        self.split_seed = split_seed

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
        if len(set(selected)) != len(selected):
            raise ValueError("input variables must be unique")

        required = set(selected) | {target}
        clean: List[Dict[str, float]] = []
        for index, row in enumerate(observations):
            if not required.issubset(row):
                raise ValueError(f"observation {index} is missing required columns")
            converted = {name: float(row[name]) for name in required}
            if not all(isfinite(value) for value in converted.values()):
                raise ValueError(f"observation {index} contains a non-finite value")
            clean.append(converted)

        indices = list(range(len(clean)))
        random.Random(self.split_seed).shuffle(indices)
        test_indices = set(indices[::self.holdout_modulus])
        train = [row for i, row in enumerate(clean) if i not in test_indices]
        test = [row for i, row in enumerate(clean) if i in test_indices]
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
        coefficients = _least_squares_qr(train, target, active)
        assert coefficients is not None
        train_mse = _mse(train, target, active, coefficients)
        current_bic = _bic(train_mse, len(train), 1)
        remaining = list(candidates)

        while remaining and len(active) < self.max_terms:
            best = None
            for candidate in remaining:
                trial_terms = active + [candidate]
                trial_coefficients = _least_squares_qr(train, target, trial_terms)
                if trial_coefficients is None:
                    continue
                trial_mse = _mse(train, target, trial_terms, trial_coefficients)
                score = _bic(trial_mse, len(train), len(trial_terms) + 1)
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
            expression=expression,
        )
