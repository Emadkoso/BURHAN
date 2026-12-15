"""Five-minute SENTIENCE evaluation: deception filtering, temporal memory, audit records."""
from __future__ import annotations

import json

from sentience import BeliefStore, BudgetConfig, CellPerception, SignClaim, TIIEngine, TileType


def main() -> None:
    print("SENTIENCE Evaluation Demo")
    print("=" * 32)

    # 1) A sign makes a claim; the NPC later checks it against direct observation.
    beliefs = BeliefStore(BudgetConfig())
    sign = CellPerception(
        x=1, y=1, tile_type=TileType.SIGN.value,
        sign_claim=SignClaim(kind="goal", x=4, y=4),
        sign_source="untrusted_sign_01",
    )
    beliefs.update_from_observation(step=0, visible_cells=[sign])
    before = beliefs.get_source_trust("untrusted_sign_01").trust_score
    beliefs.update_from_observation(
        step=1,
        visible_cells=[CellPerception(x=4, y=4, tile_type=TileType.HAZARD.value, hazard_damage=5.0)],
    )
    after = beliefs.get_source_trust("untrusted_sign_01").trust_score
    deception = {
        "source": "untrusted_sign_01",
        "trust_before": before,
        "trust_after": after,
        "contradictions": beliefs.get_source_trust("untrusted_sign_01").claims_contradicted,
        "deceptions_detected": beliefs.deceptions_detected,
    }
    assert deception["contradictions"] == 1 and after < before
    print("\n[1/3] Deception filtering")
    print(json.dumps(deception, indent=2))

    # 2) TII records a fact change as temporal history using logical ticks.
    tii = TIIEngine(ticks_per_game_day=86400, seed=7)
    tii.advance_tick()
    tii.observe("north_gate", {"state": "closed"}, source="direct_sensor",
                evidence_level="verified_fact", confidence=1.0)
    tii.advance_tick()
    tii.observe("north_gate", {"state": "open"}, source="direct_sensor",
                evidence_level="verified_fact", confidence=1.0)
    temporal = list(tii.temporal_memory)
    assert temporal and temporal[-1]["changed"]["state"]["before"] == "closed"
    assert temporal[-1]["changed"]["state"]["after"] == "open"
    print("\n[2/3] Temporal memory")
    print(json.dumps(temporal[-1], indent=2, ensure_ascii=False))

    # 3) Record a decision and an execution outcome for an inspectable audit trail.
    decision = tii.make_decision(
        goal="cross safely",
        alternatives=[{"name": "cross"}, {"name": "wait"}],
        chosen_option="wait",
        reasons=["The gate state changed; request a fresh host-side safety check."],
        evidence_used=list(tii.evidence_memory.values()),
        assumptions={"movement_executor_validates_clearance": True},
        risks={"stale_observation": "medium"},
    )
    execution = tii.execute(lambda: {"accepted": True, "action": "wait"},
                            action_name="npc_wait", test=lambda result: result["accepted"])
    audit = {
        "decision_id": decision.decision_id,
        "chosen_option": decision.chosen_option,
        "execution_record": execution,
        "system_log_count": len(tii.system_logs),
        "event_count": len(tii.events),
        "logical_tick": tii.current_tick,
        "schema_version": tii.to_dict()["schema_version"],
    }
    assert execution["status"] == "success"
    print("\n[3/3] Decision and audit trail")
    print(json.dumps(audit, indent=2, ensure_ascii=False))
    print("\nPASS: all three evaluation checks completed.")


if __name__ == "__main__":
    main()
