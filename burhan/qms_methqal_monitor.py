"""Optional read-only QMS-METHQAL monitor for UniversalAgentBrain."""
from __future__ import annotations
from math import isfinite, sqrt
from typing import Any, Dict, Mapping, Sequence, Tuple
from burhan.universal_agent import AgentTool

class QMSMethqalMonitor:
    """Stateful per-instance monitor. Inputs are standardized signed deviations."""
    def __init__(self, node_names: Sequence[str], weights: Sequence[Sequence[float]], *,
                 alpha: float = 0.70, beta: float = 0.25, gamma: float = 0.50,
                 tau: float = 0.0, eta: float = 0.97, lambda_pm: float = 1.0,
                 lambda_max: float = 2.0, kappa_max: float = 1.0) -> None:
        self.node_names = tuple(node_names)
        n = len(self.node_names)
        if n == 0 or any(not isinstance(x, str) or not x.strip() for x in self.node_names):
            raise ValueError("node_names must be non-empty strings")
        if len(set(self.node_names)) != n:
            raise ValueError("node_names must be unique")
        if len(weights) != n or any(len(row) != n for row in weights):
            raise ValueError("weights must be a square matrix matching node_names")
        matrix = tuple(tuple(float(v) for v in row) for row in weights)
        if not all(isfinite(v) and v >= 0.0 for row in matrix for v in row):
            raise ValueError("weights must be finite and non-negative")
        params = (alpha, beta, gamma, tau, eta, lambda_pm, lambda_max, kappa_max)
        if any(isinstance(v, bool) or not isfinite(float(v)) for v in params):
            raise ValueError("all parameters must be finite numbers")
        if alpha < 0 or beta < 0 or alpha + beta >= 1:
            raise ValueError("alpha and beta must be non-negative with alpha + beta < 1")
        if gamma < 0 or tau < 0 or not 0 <= eta < 1:
            raise ValueError("gamma/tau must be non-negative and eta must be in [0, 1)")
        if min(lambda_pm, lambda_max, kappa_max) < 0:
            raise ValueError("readout weights must be non-negative")
        self.alpha, self.beta, self.gamma = float(alpha), float(beta), float(gamma)
        self.tau, self.eta = float(tau), float(eta)
        self.lambda_pm, self.lambda_max = float(lambda_pm), float(lambda_max)
        self.kappa_max = float(kappa_max)
        self.w_tilde = tuple(tuple(v / max(1.0, sum(row)) for v in row) for row in matrix)
        self.reset()

    def reset(self) -> None:
        self._p = [0.0] * len(self.node_names)
        self._m = [0.0] * len(self.node_names)
        self._tick = 0

    def observe(self, deviations: Mapping[str, float], *,
                external: Mapping[str, float] | None = None, reset: bool = False) -> Dict[str, Any]:
        if not isinstance(deviations, Mapping) or set(deviations) != set(self.node_names):
            raise ValueError("deviations must provide exactly one value per component")
        if external is not None and (not isinstance(external, Mapping) or set(external) != set(self.node_names)):
            raise ValueError("external must provide exactly one value per component")
        if not isinstance(reset, bool):
            raise TypeError("reset must be bool")
        try:
            b = [float(deviations[name]) for name in self.node_names]
            q = [0.0] * len(b) if external is None else [float(external[name]) for name in self.node_names]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("deviations and external inputs must be numeric") from exc
        if not all(isfinite(v) for v in b + q):
            raise ValueError("deviations and external inputs must be finite")
        if reset:
            self.reset()
        n = len(self.node_names)
        next_p = []
        for i in range(n):
            propagated = self.beta * sum(self.w_tilde[i][j] * self._p[j] for j in range(n))
            u = self.alpha * self._p[i] + propagated + self.gamma * b[i] + q[i]
            next_p.append((1.0 if u > 0 else -1.0 if u < 0 else 0.0) * max(0.0, abs(u) - self.tau))
        next_m = [self.eta * self._m[i] + (1.0 - self.eta) * next_p[i] for i in range(n)]
        self._p, self._m = next_p, next_m
        self._tick += 1
        p_norm = sqrt(sum(v * v for v in next_p))
        m_norm = sqrt(sum(v * v for v in next_m))
        return {
            "tick": self._tick,
            "p_state": dict(zip(self.node_names, next_p)),
            "mithqal_memory": dict(zip(self.node_names, next_m)),
            "score_p_l2": p_norm,
            "score_pm": p_norm + self.lambda_pm * m_norm,
            "score_max": max(abs(b[i]) + self.lambda_max * abs(next_p[i]) + self.kappa_max * abs(next_m[i]) for i in range(n)),
            "local_deviations": dict(zip(self.node_names, b)),
            "interpretation": "Experimental readouts only; not a calibrated probability, causal diagnosis, failure prediction, or action recommendation.",
        }

    def as_agent_tool(self) -> AgentTool:
        def handle(arguments: Dict[str, Any]) -> Dict[str, Any]:
            if not isinstance(arguments, dict):
                raise TypeError("tool arguments must be an object")
            return self.observe(arguments.get("deviations"), external=arguments.get("external"), reset=arguments.get("reset", False))
        return AgentTool(name="qms_methqal_monitor",
            description="Read-only experimental QMS-METHQAL monitor for standardized deviations; returns p state, EWMA Mithqal memory and scores. No causal diagnosis or actions.",
            handler=handle, requires_approval=False, version="0.1.0-experimental")