"""V28: finite-hypothesis active inquiry. Experimental, not a truth oracle."""
from dataclasses import dataclass
from math import isfinite
from typing import Callable, Sequence


@dataclass(frozen=True)
class Inquiry:
    point: float
    disagreement: float


def next_question(hypotheses: Sequence[Callable[[float], float]],
                  candidates: Sequence[float], asked: Sequence[float] = ()) -> Inquiry:
    """Choose maximum prediction variance; ties follow candidate order."""
    if len(hypotheses) < 2:
        raise ValueError("at least two hypotheses required")
    available = [x for x in candidates if x not in asked]
    if not available:
        raise ValueError("no unqueried candidates")
    best = None
    for x in available:
        values = [float(h(x)) for h in hypotheses]
        if not all(isfinite(v) for v in values):
            raise ValueError("non-finite prediction")
        mean = sum(values) / len(values)
        score = sum((v - mean) ** 2 for v in values) / len(values)
        if best is None or score > best.disagreement:
            best = Inquiry(x, score)
    return best


def update(hypotheses, x, observed, tolerance):
    """Eliminate hypotheses inconsistent with a bounded-error observation.
    Empty survivors mean model mismatch, not permission to invent a solution.
    """
    if not isfinite(observed) or not isfinite(tolerance) or tolerance < 0:
        raise ValueError("invalid observation or tolerance")
    return [h for h in hypotheses if isfinite(float(h(x)))
            and abs(float(h(x)) - observed) <= tolerance]


def inquire(hypotheses, candidates, oracle, budget, tolerance=0.0):
    """Oracle is called only at selected points; caller controls its provenance."""
    if budget < 0 or not isfinite(tolerance) or tolerance < 0:
        raise ValueError("invalid budget or tolerance")
    survivors = list(hypotheses)
    remaining = list(dict.fromkeys(candidates))
    log = []
    for _ in range(budget):
        if len(survivors) <= 1 or not remaining:
            break
        q = next_question(survivors, remaining)
        if q.disagreement == 0:
            break
        observed = oracle(q.point)
        survivors = update(survivors, q.point, observed, tolerance)
        log.append((q.point, observed, len(survivors)))
        remaining.remove(q.point)
    status = ("MODEL_MISMATCH" if not survivors else
              "SINGLE_SURVIVOR" if len(survivors) == 1 else "UNRESOLVED")
    return status, survivors, log
