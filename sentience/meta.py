"""Meta-Awareness (mu_t) runtime monitor and intervention layer."""

from __future__ import annotations

from dataclasses import dataclass

from sentience.numeric import clamp_finite_unit_interval, finite_float


@dataclass
class MetaIntervention:
    should_activate_escape: bool = False
    should_demote_goal: bool = False
    should_reorder_subgoals: bool = False
    should_raise_hazard_cost: bool = False
    energy_critical: bool = False
    low_confidence_alert: bool = False
    source_contradiction_alert: bool = False


class MetaMonitor:
    """Monitors stuck state, belief/source contradictions, consecutive A* failures, energy rate, and confidence."""

    def __init__(self) -> None:
        self.consecutive_astar_failures: int = 0
        self.total_interventions: int = 0

    def reset_episode(self) -> None:
        self.consecutive_astar_failures = 0

    def evaluate(
        self,
        is_stuck: bool,
        has_contradiction: bool,
        astar_failed: bool,
        energy: float,
        max_energy: float,
        energy_drop_rate: float,
        estimated_steps_to_goal: int,
        confidence: float,
        has_source_contradiction: bool = False,
    ) -> MetaIntervention:
        for name, value in (("is_stuck", is_stuck), ("has_contradiction", has_contradiction),
                            ("astar_failed", astar_failed),
                            ("has_source_contradiction", has_source_contradiction)):
            if not isinstance(value, bool):
                raise TypeError("%s must be a bool" % name)
        energy = max(0.0, finite_float(energy, "energy"))
        max_energy = max(0.0, finite_float(max_energy, "max_energy"))
        energy_drop_rate = max(0.0, finite_float(energy_drop_rate, "energy_drop_rate"))
        confidence = clamp_finite_unit_interval(confidence, "confidence")
        try:
            steps_to_goal = int(estimated_steps_to_goal)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("estimated_steps_to_goal must be a non-negative integer") from exc
        if isinstance(estimated_steps_to_goal, bool) or steps_to_goal != estimated_steps_to_goal or steps_to_goal < 0:
            raise ValueError("estimated_steps_to_goal must be a non-negative integer")
        estimated_steps_to_goal = steps_to_goal

        if astar_failed:
            self.consecutive_astar_failures += 1
        else:
            self.consecutive_astar_failures = 0

        energy_critical = (
            energy_drop_rate > 0 and estimated_steps_to_goal > 0 and (energy / energy_drop_rate) < estimated_steps_to_goal
        ) or (max_energy > 0 and (energy / max_energy) < 0.25)

        low_conf = confidence < 0.35

        intervene_escape = is_stuck or self.consecutive_astar_failures >= 2
        demote_goal = self.consecutive_astar_failures >= 2
        reorder = demote_goal or energy_critical or low_conf or has_source_contradiction
        raise_hazard = has_contradiction or energy_critical

        if intervene_escape or demote_goal or reorder or raise_hazard:
            self.total_interventions += 1

        return MetaIntervention(
            should_activate_escape=intervene_escape,
            should_demote_goal=demote_goal,
            should_reorder_subgoals=reorder,
            should_raise_hazard_cost=raise_hazard,
            energy_critical=energy_critical,
            low_confidence_alert=low_conf,
            source_contradiction_alert=has_source_contradiction,
        )
