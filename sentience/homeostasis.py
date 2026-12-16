"""Operational homeostasis variables for SENTIENCE NPCs.

These are strictly engineering control variables (not subjective feelings).
"""

from __future__ import annotations

from dataclasses import dataclass

from sentience.numeric import clamp_finite_unit_interval, finite_float


@dataclass
class HomeostasisState:
    energy: float = 100.0
    max_energy: float = 100.0
    stress: float = 0.0
    confidence: float = 0.7
    uncertainty: float = 0.5
    memory_pressure: float = 0.0
    goal_progress: float = 0.0

    def __post_init__(self) -> None:
        self.energy = max(0.0, finite_float(self.energy, "energy"))
        self.max_energy = finite_float(self.max_energy, "max_energy")
        if self.max_energy <= 0:
            raise ValueError("max_energy must be positive")
        self.stress = clamp_finite_unit_interval(self.stress, "stress")
        self.confidence = clamp_finite_unit_interval(self.confidence, "confidence")
        self.uncertainty = clamp_finite_unit_interval(self.uncertainty, "uncertainty")
        self.memory_pressure = clamp_finite_unit_interval(self.memory_pressure, "memory_pressure")
        self.goal_progress = clamp_finite_unit_interval(self.goal_progress, "goal_progress")

    @property
    def energy_ratio(self) -> float:
        max_energy = finite_float(self.max_energy, "max_energy")
        if max_energy <= 0:
            return 0.0
        energy = max(0.0, finite_float(self.energy, "energy"))
        return clamp_finite_unit_interval(energy / max_energy, "energy_ratio")


class HomeostasisController:
    """Maintains operational internal state and modulates planning costs/priorities."""

    def __init__(self, max_energy: float = 100.0) -> None:
        self.state = HomeostasisState(energy=max_energy, max_energy=max_energy)

    def update(
        self,
        energy: float,
        last_event: str,
        last_damage: float,
        belief_ratio: float,
        unknown_ratio: float,
        goal_progress: float,
        prediction_error: float = 0.0,
    ) -> HomeostasisState:
        energy = max(0.0, finite_float(energy, "energy"))
        last_damage = max(0.0, finite_float(last_damage, "last_damage"))
        belief_ratio = clamp_finite_unit_interval(belief_ratio, "belief_ratio")
        unknown_ratio = clamp_finite_unit_interval(unknown_ratio, "unknown_ratio")
        goal_progress = clamp_finite_unit_interval(goal_progress, "goal_progress")
        prediction_error = max(0.0, finite_float(prediction_error, "prediction_error"))
        self.state.energy = energy
        self.state.memory_pressure = belief_ratio
        self.state.uncertainty = clamp_finite_unit_interval(
            0.85 * unknown_ratio + 0.3 * prediction_error, "uncertainty"
        )
        self.state.goal_progress = goal_progress

        # Stress increases on damage, blocked moves, low energy, or prediction errors; decays otherwise
        stress_delta = -0.06
        if last_damage > 0:
            stress_delta += min(0.35, 0.12 + last_damage / max(1.0, self.state.max_energy))
        if last_event == "blocked":
            stress_delta += 0.15
        if self.state.energy_ratio < 0.3:
            stress_delta += 0.12
        if prediction_error > 0.3:
            stress_delta += 0.10 * prediction_error
        self.state.stress = max(0.0, min(1.0, self.state.stress + stress_delta))

        # Confidence rises on smooth progress, falls on errors/blocks/damage
        conf_delta = 0.03
        if last_event in ("blocked", "hazard", "crack", "trap"):
            conf_delta = -0.12
        elif prediction_error > 0.3:
            conf_delta = -0.08
        elif last_event in ("picked_key", "unlocked_door", "collected_cache", "goal_reached"):
            conf_delta = 0.12
        self.state.confidence = max(0.05, min(0.98, self.state.confidence + conf_delta))

        return self.state

    def hazard_multiplier(self, documented_hazard_damage: float = 0.0) -> float:
        documented_hazard_damage = max(
            0.0, finite_float(documented_hazard_damage, "documented_hazard_damage")
        )
        if documented_hazard_damage >= self.state.energy and documented_hazard_damage > 0:
            return 25.0
        mult = 1.0
        if self.state.energy_ratio < 0.3:
            mult *= 2.0
        if self.state.stress > 0.8:
            mult *= 1.5
        return mult

    def should_prefer_explore(self) -> bool:
        return self.state.uncertainty > 0.7

    def needs_consolidation(self) -> bool:
        return self.state.memory_pressure > 0.8

    def recommended_blacklist_ttl(self, base_ttl: int = 5) -> int:
        if self.state.stress > 0.8:
            return int(base_ttl * 2)
        return base_ttl

    def recommended_relay_consecutive_max(self, base_max: int = 3) -> int:
        if self.state.stress > 0.8:
            return max(1, base_max - 1)
        return base_max
