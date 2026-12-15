"""Independent A* Belief-only single-seed trace for V11 (diagnostics only).

Records the visible sign-claim order and the last claim source alongside the
baseline's actual command. It does not modify the agent or engine behavior.
"""
from __future__ import annotations

import json
from benchmarks.baselines import AStarBeliefOnlyAgent
from benchmarks.v11_real_game_experiment import DynamicFacilityEnv
from sentience.types import TileType


def run_trace(seed: int = 0, max_steps: int = 120):
    env = DynamicFacilityEnv(seed=seed)
    agent = AStarBeliefOnlyAgent(seed=seed, max_nodes=200)
    agent.reset_episode()
    obs = env.get_observation()
    rows = []
    last_claim_source = None
    last_claim_goal = None

    for tick in range(max_steps):
        if env.done:
            break

        # Mirror the baseline's claim iteration order for diagnostic attribution.
        visible_claims = []
        for cell in obs.visible_cells:
            claim = cell.sign_claim
            if claim is not None and claim.kind == "goal":
                item = {
                    "sign_at": [cell.x, cell.y],
                    "claimed_goal": [claim.x, claim.y],
                    "source": cell.sign_source,
                }
                visible_claims.append(item)
                last_claim_source = cell.sign_source
                last_claim_goal = (claim.x, claim.y)

        before = tuple(env.npc_pos)
        has_key_before = obs.has_key
        energy_before = obs.energy
        cmd = agent.step(obs)

        # Reconstruct the target-priority reason from the baseline's exact branches.
        caches = [c for c, b in agent.beliefs.cells.items() if b.tile_type == TileType.CACHE.value]
        keys = [c for c, b in agent.beliefs.cells.items() if b.tile_type == TileType.KEY.value]
        goals = [c for c, b in agent.beliefs.cells.items() if b.tile_type == TileType.GOAL.value]
        closed_gates = [c for c, b in agent.beliefs.cells.items()
                        if b.tile_type == TileType.GATE.value and not b.gate_open]
        relays = [c for c, b in agent.beliefs.cells.items()
                  if b.tile_type == TileType.RELAY.value and not b.relay_active]

        if energy_before < 35.0 and caches:
            selected_target = min(caches, key=lambda c: abs(c[0]-before[0]) + abs(c[1]-before[1]))
            target_reason = "energy_cache_priority"
            source_used = None
        elif not has_key_before and keys:
            selected_target = min(keys, key=lambda c: abs(c[0]-before[0]) + abs(c[1]-before[1]))
            target_reason = "key_priority"
            source_used = None
        elif goals:
            selected_target = goals[0]
            target_reason = "directly_observed_goal"
            source_used = "direct_observation"
        elif closed_gates and relays:
            selected_target = relays[0]
            target_reason = "relay_priority"
            source_used = None
        else:
            selected_target = agent.naive_claimed_goal
            target_reason = "last_unverified_sign_claim" if selected_target is not None else "frontier_fallback"
            source_used = last_claim_source if selected_target is not None else None

        belief_goals = sorted(
            [list(c) for c, b in agent.beliefs.cells.items() if b.tile_type == TileType.GOAL.value]
        )
        claimed_goal = list(agent.naive_claimed_goal) if agent.naive_claimed_goal is not None else None
        obs = env.step(cmd.action)

        rows.append({
            "tick": tick,
            "position_before": list(before),
            "action": cmd.action.value,
            "position_after": list(env.npc_pos),
            "selected_target": list(selected_target) if selected_target is not None else None,
            "target_reason": target_reason,
            "belief_goal_directly_observed": belief_goals,
            "naive_claimed_goal": claimed_goal,
            "visible_goal_claims_in_processing_order": visible_claims,
            "last_claim_source": last_claim_source,
            "last_claim_goal": list(last_claim_goal) if last_claim_goal is not None else None,
            "source_used_for_target": source_used,
            "source_trust": None,
            "source_trust_status": "not_implemented_in_astar_belief_only",
            "algorithm": cmd.algorithm_used,
            "intent_reason": cmd.intent_reason,
            "nodes_expanded_this_tick": cmd.nodes_expanded,
            "energy_before": round(energy_before, 3),
            "energy_after": round(env.energy, 3),
            "has_key_after": env.has_key,
            "event": env.last_event,
            "goal_reached": env.goal_reached,
        })

    return {
        "experiment": "V11 AStarBeliefOnly independent single-seed trace",
        "seed": seed,
        "scenario": "Dynamic Facility 19x19",
        "start": [2, 2],
        "true_goal": [16, 16],
        "liar_sign": {"at": [3, 2], "claim": [2, 16], "source": "lying_poster"},
        "honest_sign": {"at": [3, 5], "claim": [16, 16], "source": "honest_radio"},
        "steps": len(rows),
        "goal_completed": env.goal_reached,
        "final_position": list(env.npc_pos),
        "source_trust_implemented": False,
        "rows": rows,
    }


if __name__ == "__main__":
    print(json.dumps(run_trace(seed=0), indent=2))
