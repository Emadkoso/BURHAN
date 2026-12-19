"""Optional, read-only CIM propagation monitor for UniversalAgentBrain."""
from __future__ import annotations
from math import isfinite, sqrt
from typing import Any, Dict, Mapping, Sequence, Tuple
from burhan.universal_agent import AgentTool


class CIMPropagationMonitor:
    """Stateful CIM monitor exposed as an optional Agent Brain tool.

    weights[i][j] means component j influences component i. Inputs are
    already-standardized signed deviations b_t, not raw sensor readings.
    """
    def __init__(self, node_names: Sequence[str], weights: Sequence[Sequence[float]],
                 *, alpha: float = 0.30, beta: float = 0.40, gamma: float = 1.0,
                 tau: float = 0.01, local_threshold: float = 0.25,
                 signal_threshold: float = 0.10) -> None:
        self.node_names = tuple(node_names)
        n = len(self.node_names)
        if n == 0 or any(not isinstance(x, str) or not x.strip() for x in self.node_names):
            raise ValueError("node_names must contain non-empty strings")
        if len(set(self.node_names)) != n:
            raise ValueError("node_names must be unique")
        if len(weights) != n or any(len(row) != n for row in weights):
            raise ValueError("weights must be a square matrix matching node_names")
        matrix = tuple(tuple(float(v) for v in row) for row in weights)
        if not all(isfinite(v) and v >= 0.0 for row in matrix for v in row):
            raise ValueError("weights must be finite and non-negative")
        for name, value in (("alpha", alpha), ("beta", beta), ("gamma", gamma),
                            ("tau", tau), ("local_threshold", local_threshold),
                            ("signal_threshold", signal_threshold)):
            if not isfinite(float(value)):
                raise ValueError(name + " must be finite")
        if alpha < 0.0 or beta < 0.0 or alpha + beta >= 1.0:
            raise ValueError("alpha and beta must be non-negative with alpha + beta < 1")
        if gamma <= 0.0:
            raise ValueError("gamma must be positive")
        if tau < 0.0 or local_threshold < 0.0 or signal_threshold < 0.0:
            raise ValueError("thresholds must be non-negative")
        self.alpha, self.beta, self.gamma = float(alpha), float(beta), float(gamma)
        self.tau = float(tau)
        self.local_threshold = float(local_threshold)
        self.signal_threshold = float(signal_threshold)
        self.weights = matrix
        self.w_tilde = self._normalize(matrix)
        self._state = [0.0] * n
        self._tick = 0

    @staticmethod
    def _normalize(weights: Tuple[Tuple[float, ...], ...]) -> Tuple[Tuple[float, ...], ...]:
        return tuple(tuple(v / max(1.0, sum(row)) for v in row) for row in weights)

    def reset(self) -> None:
        """Reset recurrent state between independent monitoring episodes."""
        self._state = [0.0] * len(self.node_names)
        self._tick = 0

    def observe(self, deviations: Mapping[str, float], *,
                external: Mapping[str, float] | None = None,
                reset: bool = False) -> Dict[str, Any]:
        """Consume one current deviation vector; no future data or labels."""
        if not isinstance(deviations, Mapping) or set(deviations) != set(self.node_names):
            raise ValueError("deviations must provide exactly one value for every component")
        if external is not None and (
            not isinstance(external, Mapping) or set(external) != set(self.node_names)
        ):
            raise ValueError("external must provide exactly one value for every component")
        b = [float(deviations[name]) for name in self.node_names]
        q = [0.0] * len(b) if external is None else [float(external[name]) for name in self.node_names]
        if not all(isfinite(v) for v in b + q):
            raise ValueError("deviations and external inputs must be finite")
        if not isinstance(reset, bool):
            raise TypeError("reset must be a bool")
        if reset:
            self.reset()
        previous = self._state
        propagated = [
            self.beta * sum(self.w_tilde[i][j] * previous[j] for j in range(len(b)))
            for i in range(len(self.node_names))
        ]
        next_state = []
        for i in range(len(self.node_names)):
            u = self.alpha * previous[i] + propagated[i]
            u += self.gamma * b[i] + q[i]
            next_state.append((1.0 if u > 0 else -1.0 if u < 0 else 0.0)
                              * max(0.0, abs(u) - self.tau))
        self._state = next_state
        self._tick += 1
        impacts = dict(zip(self.node_names, next_state))
        propagated_impacts = dict(zip(self.node_names, propagated))
        local = dict(zip(self.node_names, b))
        candidates = [
            name for i, name in enumerate(self.node_names)
            if abs(next_state[i]) >= self.signal_threshold
            and abs(propagated[i]) >= self.signal_threshold
            and abs(b[i]) < self.local_threshold
        ]
        return {
            "tick": self._tick,
            "score_l2": sqrt(sum(v * v for v in next_state)),
            "component_impacts": impacts,
            "propagated_impacts": propagated_impacts,
            "local_deviations": local,
            "local_anomaly_components": [
                name for i, name in enumerate(self.node_names)
                if abs(b[i]) >= self.local_threshold
            ],
            "propagation_candidates": candidates,
            "interpretation": (
                "CIM propagation candidate only; not a causal diagnosis, "
                "failure probability, or action recommendation."
            ),
        }

    def as_agent_tool(self) -> AgentTool:
        """Return a read-only tool accepted by UniversalAgentBrain."""
        def handle(arguments: Dict[str, Any]) -> Dict[str, Any]:
            if not isinstance(arguments, dict):
                raise TypeError("tool arguments must be an object")
            return self.observe(
                arguments.get("deviations"),
                external=arguments.get("external"),
                reset=arguments.get("reset", False),
            )
        return AgentTool(
            name="cim_propagation_monitor",
            description=(
                "Read-only CIM analysis of one current standardized deviation "
                "vector over a configured component graph. Returns component "
                "impact scores and possible propagation candidates. It does not "
                "establish causation, predict failure probability, or take action."
            ),
            handler=handle,
            requires_approval=False,
            version="0.1.0-experimental",
        )
