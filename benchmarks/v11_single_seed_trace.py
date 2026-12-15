"""Single-seed, tick-by-tick V11 diagnostic trace (no engine changes)."""
from __future__ import annotations

import json
from benchmarks.v11_real_game_experiment import DynamicFacilityEnv
from benchmarks.baselines import SentienceFullAgent

def run_trace(seed: int = 0, max_steps: int = 120):
    env = DynamicFacilityEnv(seed=seed)
    agent = SentienceFullAgent(seed=seed, max_nodes=200, max_energy=180.0)
    agent.reset_episode(max_energy=env.max_energy)
    obs = env.get_observation()
    rows = []
    for tick in range(max_steps):
        if env.done:
            break
        before = tuple(env.npc_pos)
        cmd = agent.step(obs)
        brain = agent.brain
        goals = sorted(brain.beliefs.special_coords["goal"])
        source_state = {
            sid: {
                "trust": round(st.trust_score, 4),
                "claims_made": st.claims_made,
                "supported": st.claims_supported,
                "contradicted": st.claims_contradicted,
            }
            for sid, st in sorted(brain.beliefs.evidence.sources.items())
        }
        pending = [
            {
                "coord": list(coord),
                "source": pc.source_id,
                "claim": pc.claimed_kind,
                "received": pc.step_received,
            }
            for coord, claims in sorted(brain.beliefs.evidence.pending_claims.items())
            for pc in claims
        ]
        obs = env.step(cmd.action)
        rows.append({
            "tick": tick,
            "env_step": env.step_count,
            "pos_before": list(before),
            "action": cmd.action.value,
            "target": list(cmd.target) if cmd.target is not None else None,
            "subgoal": cmd.subgoal,
            "intent_reason": cmd.intent_reason,
            "algorithm": cmd.algorithm_used,
            "confidence": round(cmd.confidence, 4),
            "homeostasis_confidence": round(brain.homeostasis.state.confidence, 4),
            "belief_goal": [list(x) for x in goals],
            "source_trust": source_state,
            "pending_claims": pending,
            "pos_after": list(env.npc_pos),
            "event": env.last_event,
            "energy": round(env.energy, 2),
            "goal_reached": env.goal_reached,
        })
        if env.done:
            break
    return {
        "experiment": "V11 single-seed diagnostic trace",
        "seed": seed,
        "start": [2, 2],
        "liar_sign": {"at": [3, 2], "claim": [2, 16], "source": "lying_poster"},
        "honest_sign": {"at": [3, 5], "claim": [16, 16], "source": "honest_radio"},
        "true_goal": [16, 16],
        "steps": len(rows),
        "goal_completed": env.goal_reached,
        "rows": rows,
    }

if __name__ == "__main__":
    print(json.dumps(run_trace(seed=0), indent=2))
