"""V29 experimental polynomial expansion from observed pairs.

Interpolation is not evidence of truth. Validate on independent observations.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Polynomial:
    coefficients: tuple

    def __call__(self, x):
        value = 0.0
        for c in reversed(self.coefficients):
            value = value * x + c
        return value


def interpolate(points):
    """Newton interpolation converted to power basis; distinct finite x required."""
    points = list(points)
    if not points or any(not isfinite(x) or not isfinite(y) for x, y in points):
        raise ValueError("finite nonempty observations required")
    if len({x for x, _ in points}) != len(points):
        raise ValueError("distinct x required")
    coeff = [0.0]
    basis = [1.0]
    for x, y in points:
        pred = Polynomial(tuple(coeff))(x)
        denom = Polynomial(tuple(basis))(x)
        if denom == 0:
            raise ValueError("numerically singular interpolation")
        scale = (y - pred) / denom
        for i, b in enumerate(basis):
            if i >= len(coeff):
                coeff.append(0.0)
            coeff[i] += scale * b
        nxt = [0.0] * (len(basis) + 1)
        for i, b in enumerate(basis):
            nxt[i] -= x * b
            nxt[i + 1] += b
        basis = nxt
    if not all(isfinite(c) for c in coeff):
        raise ValueError("non-finite coefficients")
    return Polynomial(tuple(coeff))


def expand(observations, max_degree=4):
    """Return nested candidate models; caller must independently validate."""
    points = list(observations)
    if max_degree < 0:
        raise ValueError("negative degree")
    return [interpolate(points[:d + 1])
            for d in range(min(max_degree + 1, len(points)))]


def select_validated(models, validation, tolerance):
    """Prefer the simplest candidate passing all held-out observations.
    None means no candidate passed; validation must not be training data.
    """
    validation = list(validation)
    if not validation or not isfinite(tolerance) or tolerance < 0:
        raise ValueError("validation and nonnegative finite tolerance required")
    if any(not isfinite(x) or not isfinite(y) for x, y in validation):
        raise ValueError("finite validation required")
    for model in models:
        if all(isfinite(model(x)) and abs(model(x) - y) <= tolerance
               for x, y in validation):
            return model
    return None
