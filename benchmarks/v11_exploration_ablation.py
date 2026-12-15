"""Controlled V11 ablation: disable only the uncertainty-driven explore preference.

This is not an exploration_rate=0 switch: the engine has no such setting.
The fallback frontier search remains enabled; only the explicit
HomeostasisController.should_prefer_explore() preference is forced off.
"""
from __future__ import annotations

import json
from statistics import mean

from benchmarks.environments.v11_dynamic_facility import DynamicFacilityEnv
from benchmarks.metrics import run_episode
from sentience.brain import NPCBrain
from sentience.types import BudgetConfig


class CountingDynamicFacilityEnv(DynamicFacilityEnv):
    def __init__(self, seed: int) -> None:
        super().__init__(seed=seed)
        self.action_counts = {"MOVE_N": 0, "MOVE_S": 0, "MOVE_E": 0, "MOVE_W": 0, "WAIT": 0, "INTERACT": 0}
        self.blocked_move_ticks = 0

    def step(self, action):
        before = self.npc_pos
        self.action_counts[action.value] = self.action_counts.get(action.value, 0) + 1
        obs = super().step(action)
        if action.value.startswith("MOVE") and self.npc_pos == before:
            self.blocked_move_ticks += 1
        return obs


class NoExplorePreferenceAgent:
    # Keep this exact name so run_episode applies the same 180-energy reset
    # used for the regular SENTIENCE Full agent in V11.
    name = "sentience_full"

    def __init__(self, seed: int) -> None:
        self.brain = NPCBrain(
            seed=seed,
            max_energy=180.0,
            budget=BudgetConfig(max_nodes_expanded_per_tick=200),
        )

    def reset_episode(self, max_energy: float = 100.0) -> None:
        self.brain.reset_episode(max_energy=max_energy)

    def step(self, obs):
        # Disable only the uncertainty > 0.7 exploration preference.
        # The normal frontier fallback remains intact.
        self.brain.homeostasis.should_prefer_explore = lambda: False
        return self.brain.step(obs)


def summarize(records):
    keys = (
        "goal_completed", "steps", "nodes_expanded", "false_trust_rate",
        "tick_time_p50_ms", "memory_footprint_kb",
    )
    out = {}
    for key in keys:
        values = [float(getattr(r, key)) for r in records]
        out[key] = round(mean(values), 5)
    out["completion_pct"] = round(100.0 * mean([float(r.goal_completed) for r in records]), 2)
    return out


def run_experiment(seeds: int = 40):
    full_records = []
    ablated_records = []
    full_actions = []
    ablated_actions = []

    for seed in range(seeds):
        env_full = CountingDynamicFacilityEnv(seed)
        full_agent = NoExplorePreferenceAgent(seed)
        full = run_episode(env_full, full_agent, max_steps=500)
        full_records.append(full)
        full_actions.append({
            "actions": dict(env_full.action_counts),
            "blocked_move_ticks": env_full.blocked_move_ticks,
            "ticks": env_full.step_count,
        })

        env_ablated = CountingDynamicFacilityEnv(seed)
        ablated_agent = NoExplorePreferenceAgent(seed)
        # Baseline full behavior: do not override should_prefer_explore.
        ablated_agent.step = ablated_agent.brain.step
        ablated = run_episode(env_ablated, ablated_agent, max_steps=500)
        ablated_records.append(ablated)
        ablated_actions.append({
            "actions": dict(env_ablated.action_counts),
            "blocked_move_ticks": env_ablated.blocked_move_ticks,
            "ticks": env_ablated.step_count,
        })

    full = summarize(ablated_records)
    no_preference = summarize(full_records)
    return {
        "experiment": "V11 uncertainty-driven exploration preference ablation",
        "seeds": seeds,
        "maze": "Dynamic Facility 19x19",
        "control": "SENTIENCE Full, default behavior",
        "ablation": "should_prefer_explore forced False; fallback frontier search retained",
        "control_metrics": full,
        "ablation_metrics": no_preference,
        "paired_mean_step_delta_ablation_minus_control": round(
            mean([a.steps - c.steps for a, c in zip(full_records, ablated_records)]), 5
        ),
        "control_action_counts": {
            key: round(mean([row["actions"][key] for row in ablated_actions]), 3)
            for key in ablated_actions[0]["actions"]
        },
        "ablation_action_counts": {
            key: round(mean([row["actions"][key] for row in full_actions]), 3)
            for key in full_actions[0]["actions"]
        },
        "control_blocked_move_ticks_mean": round(mean([x["blocked_move_ticks"] for x in ablated_actions]), 3),
        "ablation_blocked_move_ticks_mean": round(mean([x["blocked_move_ticks"] for x in full_actions]), 3),
        "per_seed": [
            {
                "seed": i,
                "control_steps": int(ablated_records[i].steps),
                "ablation_steps": int(full_records[i].steps),
                "control_completed": bool(ablated_records[i].goal_completed),
                "ablation_completed": bool(full_records[i].goal_completed),
            }
            for i in range(seeds)
        ],
        "interpretation_guardrail": (
            "This ablation disables only the uncertainty-triggered preference for frontier exploration. "
            "It does not disable all frontier exploration and is not an exploration_rate=0 experiment."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run_experiment(seeds=40), indent=2))
