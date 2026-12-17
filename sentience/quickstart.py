"""Dependency-free SENTIENCE quickstart demonstration."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

from sentience import BeliefStore, BudgetConfig, CellPerception, SignClaim, TIIEngine, TileType


@dataclass(frozen=True)
class QuickstartResult:
    passed_checks: int
    total_checks: int
    checks: Tuple[str, ...]

    @property
    def success(self) -> str:
        return f"{self.passed_checks}/{self.total_checks}"

    @property
    def passed(self) -> bool:
        return self.passed_checks == self.total_checks

    def __str__(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        return f"SENTIENCE quickstart: {status} ({self.success}); checks: {', '.join(self.checks)}"


def run_demo() -> QuickstartResult:
    """Run local deception, temporal-memory, and decision-audit smoke checks."""
    checks = []
    beliefs = BeliefStore(BudgetConfig())
    sign = CellPerception(
        x=1, y=1, tile_type=TileType.SIGN.value,
        sign_claim=SignClaim(kind="goal", x=4, y=4),
        sign_source="quickstart_sign",
    )
    beliefs.update_from_observation(step=0, visible_cells=[sign])
    beliefs.update_from_observation(
        step=1,
        visible_cells=[CellPerception(x=4, y=4, tile_type=TileType.HAZARD.value, hazard_damage=5.0)],
    )
    source = beliefs.get_source_trust("quickstart_sign")
    assert source.claims_contradicted == 1 and source.trust_score < 0.35
    checks.append("deception-feedback")

    tii = TIIEngine(ticks_per_game_day=86400, seed=7)
    tii.advance_tick()
    tii.observe("north_gate", {"state": "closed"}, source="direct_sensor",
                evidence_level="verified_fact", confidence=1.0)
    tii.advance_tick()
    tii.observe("north_gate", {"state": "open"}, source="direct_sensor",
                evidence_level="verified_fact", confidence=1.0)
    history = list(tii.temporal_memory)
    assert history and history[-1]["changed"]["state"]["before"] == "closed"
    assert history[-1]["changed"]["state"]["after"] == "open"
    checks.append("temporal-memory")

    decision = tii.make_decision(
        goal="cross safely",
        alternatives=[{"name": "cross"}, {"name": "wait"}],
        chosen_option="wait",
        reasons=["Request a fresh host-side safety check."],
        evidence_used=list(tii.evidence_memory.values()),
        assumptions={"host_validates_movement": True},
        risks={"stale_observation": "medium"},
    )
    execution = tii.execute(lambda: {"accepted": True, "action": "wait"},
                            action_name="npc_wait", test=lambda result: result["accepted"])
    assert decision.chosen_option == "wait" and execution["status"] == "success"
    checks.append("decision-audit")
    return QuickstartResult(len(checks), 3, tuple(checks))
