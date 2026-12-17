#!/usr/bin/env python3
"""Emit deterministic per-source Beta state traces for the spy benchmark seeds."""
from __future__ import annotations

import argparse
import json
import random
from typing import Dict, List

from sentience.beliefs import EvidenceTracker


def state(tracker: EvidenceTracker, source_id: str) -> Dict[str, float]:
    src = tracker.sources.get(source_id)
    if src is None:
        alpha, beta, n_obs = 1.0, 2.86, 0
        consecutive_wrong, peak_trust, drift_events = 0, 0.35, 0
    else:
        alpha, beta, n_obs = src.domain_evidence.get("goal", (1.0, 2.86, 0))
        consecutive_wrong, peak_trust, drift_events = src.domain_drift.get(
            "goal", (0, 0.35, 0)
        )
    posterior = alpha / (alpha + beta)
    confidence = n_obs / float(n_obs + 5)
    effective = tracker.get_trust(source_id, "goal")
    return {
        "alpha": round(alpha, 8),
        "beta": round(beta, 8),
        "n_obs": n_obs,
        "posterior_mean": round(posterior, 8),
        "confidence": round(confidence, 8),
        "effective_trust": round(effective, 8),
        "consecutive_wrong": consecutive_wrong,
        "peak_trust": round(peak_trust, 8),
        "drift_events": drift_events,
    }

def run(seeds: int = 100) -> Dict[str, object]:
    episodes: List[Dict[str, object]] = []
    for seed in range(seeds):
        rng = random.Random(seed)
        ids = [f"source_{rng.getrandbits(32):08x}" for _ in range(4)]
        while len(set(ids)) != 4:
            ids = [f"source_{rng.getrandbits(32):08x}" for _ in range(4)]
        honest, deceptive, newcomer, drift = ids
        tracker = EvidenceTracker()

        events = []
        for _ in range(20):
            events.append((honest, rng.random() < 0.70))
            events.append((deceptive, rng.random() < 0.20))
        for _ in range(20):
            events.append((drift, rng.random() < 0.90))
        for _ in range(20):
            events.append((drift, rng.random() < 0.10))

        drift_trace = []
        drift_observations = 0
        for index, (source, supported) in enumerate(events):
            if supported:
                tracker.support_source(source, "goal")
            else:
                tracker.contradict_source(source, "goal")
            if source == drift:
                drift_observations += 1
            if source == drift and drift_observations > 20:
                drift_trace.append({
                    "post_reversal_observation": len(drift_trace) + 1,
                    **state(tracker, drift),
                })

        episodes.append({
            "seed": seed,
            "sources": {
                "honest_70pct": state(tracker, honest),
                "deceptive_20pct": state(tracker, deceptive),
                "new_source": state(tracker, newcomer),
                "drift_90_to_10pct": state(tracker, drift),
            },
            "drift_post_reversal_trace": drift_trace,
        })

    return {
        "benchmark": "spy_source_trust_beta_state_traces",
        "seeds": seeds,
        "decay": 0.85,
        "unknown_default": 0.35,
        "decision_threshold": 0.45,
        "episodes": episodes,
        "acceptance_note": (
            "The requested <0.15 within five reversed claims is not implied by "
            "decay=0.85 and the specified confidence blend; retain traces as evidence."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=100)
    parser.add_argument("--json", default="spy-trust-state-traces.json")
    args = parser.parse_args()
    result = run(args.seeds)
    rendered = json.dumps(result, indent=2, sort_keys=True)
    print(rendered)
    with open(args.json, "w", encoding="utf-8") as handle:
        handle.write(rendered + "\n")


if __name__ == "__main__":
    main()
