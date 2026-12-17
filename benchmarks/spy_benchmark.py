#!/usr/bin/env python3
"""Spy-source benchmark: stochastic source reliability, unseen sources, and drift.

This benchmark isolates source-trust calibration and verifies that calibrated
trust changes the real NPCBrain.step() subgoal decision. It intentionally does
not claim navigation superiority over A*: there is no pathfinding contest here.
"""
from __future__ import annotations

import argparse
import json
import random
from typing import Dict, List

from sentience import NPCBrain
from sentience.types import BudgetConfig, CellPerception, SignClaim, WorldObservation

CALIBRATION_TRIALS = 20
DRIFT_BEFORE = 20
DRIFT_AFTER = 20
TRUST_THRESHOLD = 0.45


def _claim(brain: NPCBrain, source: str, index: int, supported: bool, step: int) -> None:
    """Register a goal claim and verify it with a direct observation."""
    sx, sy = 1000 + index * 2, 1000 + (step % 97)
    tx, ty = 2000 + index * 2, 2000 + (step % 97)
    brain.beliefs.update_from_observation(step, [CellPerception(
        x=sx, y=sy, tile_type="sign",
        sign_claim=SignClaim("goal", tx, ty), sign_source=source,
    )])
    brain.beliefs.update_from_observation(step + 1, [CellPerception(
        x=tx, y=ty, tile_type="goal" if supported else "empty",
    )])


def _episode(seed: int) -> Dict[str, object]:
    rng = random.Random(seed)
    ids = [f"source_{rng.getrandbits(32):08x}" for _ in range(4)]
    while len(set(ids)) != 4:
        ids = [f"source_{rng.getrandbits(32):08x}" for _ in range(4)]
    honest, deceptive, newcomer, drift = ids
    brain = NPCBrain(
        ticks_per_game_day=86400, seed=seed,
        budget=BudgetConfig(max_nodes_expanded_per_tick=200),
        persist_trust=True,
    )

    # Keep the drift source's chronology intact: 20 reliable claims first,
    # then 20 unreliable claims. Other sources remain independently stochastic.
    events = []
    for i in range(CALIBRATION_TRIALS):
        events.append((honest, rng.random() < 0.70))
        events.append((deceptive, rng.random() < 0.20))
    for _ in range(DRIFT_BEFORE):
        events.append((drift, rng.random() < 0.90))
    for _ in range(DRIFT_AFTER):
        events.append((drift, rng.random() < 0.10))
    for serial, (source, supported) in enumerate(events):
        _claim(brain, source, seed * 10000 + serial, supported, serial * 2)

    scores = {
        "honest_70pct": brain.beliefs.get_trust(honest, "goal"),
        "deceptive_20pct": brain.beliefs.get_trust(deceptive, "goal"),
        "new_source": brain.beliefs.get_trust(newcomer, "goal"),
        "drift_90_to_10pct": brain.beliefs.get_trust(drift, "goal"),
    }

    # Test the actual NPCBrain.step() selector using one held-out claim from the
    # best calibrated source. The target is not directly observed in this tick.
    ranked = sorted(
        ((brain.beliefs.get_trust(s, "goal"), s)
         for s in (honest, deceptive, drift)),
        reverse=True,
    )
    selected_score, selected_source = ranked[0]
    brain.reset_episode(preserve_sources=True)
    start = (10, 10)
    visible = [
        CellPerception(x=x, y=y, tile_type="empty")
        for y in range(7, 14) for x in range(7, 14)
        if (x, y) != start
    ]
    visible.append(CellPerception(
        x=start[0], y=start[1], tile_type="sign",
        sign_claim=SignClaim("goal", 25, 10), sign_source=selected_source,
    ))
    command = brain.step(WorldObservation(
        step=0, position=start, energy=100.0, max_energy=100.0,
        visible_cells=visible, scenario_name="spy_source_trust",
    ))

    return {
        "scores": scores,
        "best_calibrated_source_trust": round(selected_score, 6),
        "selected_source_role": (
            "honest_70pct" if selected_source == honest else
            "deceptive_20pct" if selected_source == deceptive else "drift_90_to_10pct"
        ),
        "npcbrain_first_subgoal": command.subgoal,
        "npcbrain_selected_trusted_claim": command.subgoal == "trusted_claim_goal",
    }


def run(seeds: int = 100) -> Dict[str, object]:
    if seeds < 20:
        raise ValueError("Use at least 20 seeds for this stochastic diagnostic.")
    episodes = [_episode(seed) for seed in range(seeds)]
    roles = ("honest_70pct", "deceptive_20pct", "new_source", "drift_90_to_10pct")
    means = {
        role: round(sum(float(e["scores"][role]) for e in episodes) / seeds, 6)
        for role in roles
    }
    threshold_rates = {
        role: sum(float(e["scores"][role]) >= TRUST_THRESHOLD for e in episodes)
        for role in roles
    }
    return {
        "benchmark": "spy_source_trust_calibration",
        "seeds": seeds,
        "design": {
            "source_ids": "opaque randomized IDs per episode",
            "honest_source": "20 claims, each independently supported with probability 0.70",
            "deceptive_source": "20 claims, each independently supported with probability 0.20",
            "new_source": "unseen; no calibration evidence",
            "drifting_source": "20 claims at 0.90 support probability, then 20 at 0.10",
            "verification": "every calibration claim is checked against a direct observation",
            "production_threshold": TRUST_THRESHOLD,
            "note": "Probabilistic source types are not deterministic labels; finite-sample overlap is expected.",
        },
        "mean_final_trust": means,
        "episodes_at_or_above_trust_threshold": threshold_rates,
        "npcbrain_step": {
            "selected_trusted_claim_goal": sum(bool(e["npcbrain_selected_trusted_claim"]) for e in episodes),
            "total": seeds,
            "first_subgoals": sorted({str(e["npcbrain_first_subgoal"]) for e in episodes}),
        },
        "guardrails": [
            "This measures source-trust calibration and its effect on NPCBrain.step() subgoal selection.",
            "It does not measure end-to-end navigation, survival, or superiority over PlainAStar.",
            "The 70% and 20% sources are stochastic; do not interpret one episode as proof of source identity.",
            "No target success thresholds are built into the environment or scorer.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=100)
    parser.add_argument("--json", default=None)
    args = parser.parse_args()
    result = run(args.seeds)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    print(rendered)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")


if __name__ == "__main__":
    main()
