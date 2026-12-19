"""Deterministic QMS-METHQAL state monitor for the BURHAN core.

Pure Python; no model, GPU, numerical package, or runtime dependency.
Inputs are caller-standardized signed deviations, not raw sensor values.
"""
from __future__ import annotations

from math import isfinite, sqrt
from typing import Any, Dict, Mapping, Optional, Sequence


class QMSMethqal:
    """Stateful, deterministic QMS-METHQAL monitor.

    The graph is fixed at construction. Each instance owns its p-state and
    Mithqal EWMA memory; call reset() between independent episodes.
    S_rank is a global magnitude readout. S_max identifies the component
    with the largest configured contribution, not a proven causal root cause.
    """

    def __init__(
        self,
        node_names: Sequence[str],
        weights: Sequence[Sequence[float]],
        *,
        alpha: float = 0.70,
        beta: float = 0.25,
        gamma: float = 0.50,
        tau: float = 0.0,
        eta: float = 0.97,
        lambda_pm: float = 1.0,
        lambda_max: float = 2.0,
        kappa_max: float = 1.0,
        lambda_p: Optional[float] = None,
        lambda_m: Optional[float] = None,
    ) -> None:
        names = tuple(node_names)
        if not names or any(not isinstance(n, str) or not n.strip() for n in names):
            raise ValueError("node_names must contain non-empty strings")
        if len(set(names)) != len(names):
            raise ValueError("node_names must be unique")
        n = len(names)
        if len(weights) != n or any(len(row) != n for row in weights):
            raise ValueError("weights must be a square matrix matching node_names")
        try:
            matrix = tuple(tuple(float(v) for v in row) for row in weights)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("weights must be numeric") from exc
        if any(not isfinite(v) or v < 0.0 for row in matrix for v in row):
            raise ValueError("weights must be finite and non-negative")

        # lambda_p/lambda_m remain accepted as compatibility aliases.
        if lambda_p is not None:
            if lambda_max != 2.0:
                raise ValueError("use only one of lambda_max and lambda_p")
            lambda_max = lambda_p
        if lambda_m is not None:
            if kappa_max != 1.0:
                raise ValueError("use only one of kappa_max and lambda_m")
            kappa_max = lambda_m
        params = {
            "alpha": alpha, "beta": beta, "gamma": gamma, "tau": tau,
            "eta": eta, "lambda_pm": lambda_pm,
            "lambda_max": lambda_max, "kappa_max": kappa_max,
        }
        checked: Dict[str, float] = {}
        for key, value in params.items():
            if isinstance(value, bool):
                raise ValueError("%s must be a finite number" % key)
            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError("%s must be a finite number" % key) from exc
            if not isfinite(number):
                raise ValueError("%s must be a finite number" % key)
            checked[key] = number
        if checked["alpha"] < 0 or checked["beta"] < 0 or checked["alpha"] + checked["beta"] >= 1:
            raise ValueError("alpha and beta must be non-negative and alpha + beta < 1")
        if checked["gamma"] < 0 or checked["tau"] < 0:
            raise ValueError("gamma and tau must be non-negative")
        if not 0 <= checked["eta"] < 1:
            raise ValueError("eta must be in [0, 1)")
        if min(checked["lambda_pm"], checked["lambda_max"], checked["kappa_max"]) < 0:
            raise ValueError("readout weights must be non-negative")

        self.node_names = names
        self.alpha, self.beta = checked["alpha"], checked["beta"]
        self.gamma, self.tau, self.eta = checked["gamma"], checked["tau"], checked["eta"]
        self.lambda_pm = checked["lambda_pm"]
        self.lambda_max, self.kappa_max = checked["lambda_max"], checked["kappa_max"]
        # Compatibility attributes for callers inspecting the previous names.
        self.lambda_p, self.lambda_m = self.lambda_max, self.kappa_max
        self.w_tilde = tuple(
            tuple(v / max(1.0, sum(row)) for v in row) for row in matrix
        )
        self.reset()

    def reset(self) -> None:
        """Clear temporal state; graph and parameters remain unchanged."""
        self._p = [0.0] * len(self.node_names)
        self._m = [0.0] * len(self.node_names)
        self._tick = 0

    @staticmethod
    def _read_vector(values: Optional[Mapping[str, float]], names: tuple[str, ...], label: str) -> list[float]:
        if values is None or not isinstance(values, Mapping) or set(values) != set(names):
            raise ValueError("%s must provide exactly one value per component" % label)
        try:
            vector = [float(values[name]) for name in names]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("%s values must be numeric" % label) from exc
        if not all(isfinite(v) for v in vector):
            raise ValueError("%s values must be finite" % label)
        return vector

    def observe(
        self,
        deviations: Mapping[str, float],
        *,
        external: Optional[Mapping[str, float]] = None,
        reset: bool = False,
    ) -> Dict[str, Any]:
        """Consume one tick of standardized deviations and return readouts."""
        b = self._read_vector(deviations, self.node_names, "deviations")
        q = [0.0] * len(b) if external is None else self._read_vector(external, self.node_names, "external")
        if not isinstance(reset, bool):
            raise TypeError("reset must be bool")
        if reset:
            self.reset()

        next_p = []
        for i in range(len(b)):
            propagated = self.beta * sum(
                self.w_tilde[i][j] * self._p[j] for j in range(len(b))
            )
            u = self.alpha * self._p[i] + propagated + self.gamma * b[i] + q[i]
            next_p.append((1.0 if u > 0 else -1.0 if u < 0 else 0.0) * max(0.0, abs(u) - self.tau))
        next_m = [
            self.eta * self._m[i] + (1.0 - self.eta) * next_p[i]
            for i in range(len(b))
        ]
        self._p, self._m = next_p, next_m
        self._tick += 1

        p_norm = sqrt(sum(v * v for v in next_p))
        m_norm = sqrt(sum(v * v for v in next_m))
        contributions = {
            self.node_names[i]: (
                abs(b[i]) + self.lambda_max * abs(next_p[i]) + self.kappa_max * abs(next_m[i])
            )
            for i in range(len(b))
        }
        dominant = max(self.node_names, key=lambda name: (contributions[name], -self.node_names.index(name)))
        s_rank = p_norm + self.lambda_pm * m_norm
        s_max = contributions[dominant]
        return {
            "tick": self._tick,
            "p_state": dict(zip(self.node_names, next_p)),
            "mithqal_memory": dict(zip(self.node_names, next_m)),
            "local_deviations": dict(zip(self.node_names, b)),
            "S_rank": s_rank,
            "S_max": s_max,
            "component_scores": contributions,
            "dominant_component": dominant,
            "interpretation": (
                "dominant_component is the largest configured score contribution; "
                "it is not a proven causal root cause. Scores are not probabilities."
            ),
        }


__all__ = ["QMSMethqal"]
