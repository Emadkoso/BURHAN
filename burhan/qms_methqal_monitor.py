"""Optional Agent Brain adapter for the BURHAN-core QMS-METHQAL engine."""
from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence

from burhan.qms_methqal import QMSMethqal
from burhan.universal_agent import AgentTool


class QMSMethqalMonitor:
    """Backward-compatible read-only AgentTool adapter over QMSMethqal."""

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
    ) -> None:
        self._engine = QMSMethqal(
            node_names,
            weights,
            alpha=alpha,
            beta=beta,
            gamma=gamma,
            tau=tau,
            eta=eta,
            lambda_pm=lambda_pm,
            lambda_p=lambda_max,
            lambda_m=kappa_max,
        )
        self.node_names = self._engine.node_names

    def reset(self) -> None:
        self._engine.reset()

    def observe(
        self,
        deviations: Mapping[str, float],
        *,
        external: Optional[Mapping[str, float]] = None,
        reset: bool = False,
    ) -> Dict[str, Any]:
        result = self._engine.observe(deviations, external=external, reset=reset)
        p = result["p_state"]
        m = result["mithqal_memory"]
        score_p = sum(value * value for value in p.values()) ** 0.5
        return {
            **result,
            "score_p_l2": score_p,
            "score_pm": result["S_rank"],
            "score_max": result["S_max"],
            "interpretation": (
                "Experimental readouts only; dominant_component is a ranked "
                "contribution, not a causal diagnosis or calibrated probability."
            ),
        }

    def as_agent_tool(self) -> AgentTool:
        def handle(arguments: Dict[str, Any]) -> Dict[str, Any]:
            if not isinstance(arguments, dict):
                raise TypeError("tool arguments must be an object")
            return self.observe(
                arguments.get("deviations"),
                external=arguments.get("external"),
                reset=arguments.get("reset", False),
            )

        return AgentTool(
            name="qms_methqal_monitor",
            description=(
                "Read-only QMS-METHQAL monitor for standardized deviations; "
                "returns p state, Mithqal memory, S_rank and S_max. "
                "The dominant component is not a causal diagnosis."
            ),
            handler=handle,
            requires_approval=False,
            version="0.2.0",
        )
