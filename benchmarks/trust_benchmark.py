#!/usr/bin/env python3
"""Paired diagnostic for SENTIENCE source-trust calibration.

This deliberately isolates the production EvidenceTracker from navigation.
It is NOT a path-planning, survival, or end-to-end NPC benchmark.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from collections import Counter
from typing import Dict, List, Tuple

from sentience.beliefs import BeliefStore
from sentience.types import BudgetConfig, CellPerception, SignClaim


def _observe_claim(store: BeliefStore, step: int, sign_xy: Tuple[int, int],
                   target_xy: Tuple[int, int], claimed_kind: str,
                   actual_kind: str, source_id: str) -> None:
    """Register a sign claim, then verify it using a later direct observation."""
    sx, sy = sign_xy
    tx, ty = target_xy
    store.update_from_observation(step, [
        CellPerception(x=sx, y=sy, tile_type="sign",
                       sign_claim=SignClaim(claimed_kind, tx, ty),
                       sign_source=source_id)
    ])
    store.update_from_observation(step + 1, [
        CellPerception(x=tx, y=ty, tile_type=actual_kind)
    ])


def _register_heldout(store: BeliefStore, step: int, sign_xy: Tuple[int, int],
                      target_xy: Tuple[int, int], kind: str,
                      source_id: str) -> None:
    sx, sy = sign_xy
    tx, ty = target_xy
    store.update_from_observation(step, [
        CellPerception(x=sx, y=sy, tile_type="sign",
                       sign_claim=SignClaim(kind, tx, ty),
                       sign_source=source_id)
    ])


def _paired_sign_test(left: List[bool], right: List[bool]) -> Dict[str, float]:
    wins = sum(a and not b for a, b in zip(left, right))
    losses = sum(b and not a for a, b in zip(left, right))
    n = wins + losses
    if n == 0:
        p_value = 1.0
    else:
        tail = sum(math.comb(n, i) for i in range(min(wins, losses) + 1))
        p_value = min(1.0, 2.0 * tail / (2 ** n))
    return {"wins": wins, "losses": losses, "ties": len(left) - n,
            "exact_two_sided_sign_p": p_value}


def run(seeds: int = 60) -> Dict[str, object]:
    if seeds < 2:
        raise ValueError("seeds must be at least 2")

    policies = {"evidence_filter": [], "last_sign": [], "random_choice": []}
    honest_trust: List[float] = []
    deceptive_trust: List[float] = []
    honest_selected = 0
    deceptive_rejected = 0
    opaque_source_examples: List[str] = []
    last_source_counts: Counter = Counter()

    for seed in range(seeds):
        rng = random.Random(seed)
        # Opaque, per-seed identifiers carry no semantic hint about source quality.
        honest_id = f"source_{rng.getrandbits(32):08x}"
        deceptive_id = f"source_{rng.getrandbits(32):08x}"
        while deceptive_id == honest_id:
            deceptive_id = f"source_{rng.getrandbits(32):08x}"
        if seed == 0:
            opaque_source_examples.extend((honest_id, deceptive_id))
        store = BeliefStore(BudgetConfig(unbounded=True))
        step = 0
        coord_pool = [(x, y) for x in range(2, 29) for y in range(2, 29)]
        rng.shuffle(coord_pool)
        coords = iter(coord_pool)

        # Four calibration signs: two independently verifiable claims per source.
        for source_id, is_honest in ((honest_id, True), (deceptive_id, False)):
            for kind in ("key", "goal"):
                sign_xy, target_xy = next(coords), next(coords)
                actual = kind if is_honest else ("hazard" if kind == "key" else "wall")
                _observe_claim(store, step, sign_xy, target_xy, kind, actual, source_id)
                step += 2

        # Two held-out claims (one true, one false), never directly revealed.
        heldout = {}
        for source_id, is_honest in ((honest_id, True), (deceptive_id, False)):
            sign_xy, target_xy = next(coords), next(coords)
            kind = "key"
            _register_heldout(store, step, sign_xy, target_xy, kind, source_id)
            heldout[source_id] = {"target": target_xy, "correct": is_honest, "kind": kind}
            step += 1

        # Balance order effects: half the seeds end with the honest source.
        last_source = honest_id if seed % 2 == 0 else deceptive_id
        last_source_counts["honest_last" if last_source == honest_id else "deceptive_last"] += 1
        trusted = store.get_trusted_claims(min_trust=0.45, current_step=step)
        trusted_by_source = {
            source_id: [claim for claim in trusted if claim.source_id == source_id]
            for source_id in (honest_id, deceptive_id)
        }
        eligible = [source_id for source_id, claims in trusted_by_source.items() if claims]
        if not eligible:
            raise AssertionError("calibrated sources produced no trusted held-out claim")
        selected_source = max(
            eligible,
            key=lambda source_id: store.get_source_trust(source_id).trust_score
        )
        random_source = rng.choice((honest_id, deceptive_id))

        policies["evidence_filter"].append(heldout[selected_source]["correct"])
        policies["last_sign"].append(heldout[last_source]["correct"])
        policies["random_choice"].append(heldout[random_source]["correct"])

        honest_score = store.get_source_trust(honest_id).trust_score
        deceptive_score = store.get_source_trust(deceptive_id).trust_score
        honest_trust.append(honest_score)
        deceptive_trust.append(deceptive_score)
        honest_selected += int(selected_source == honest_id)
        deceptive_rejected += int(selected_source != deceptive_id)

        if not (honest_score > 0.45 and deceptive_score < 0.45):
            raise AssertionError("production trust thresholds did not separate sources")

    summary = {}
    for name, outcomes in policies.items():
        summary[name] = {
            "correct": sum(outcomes),
            "total": seeds,
            "accuracy_pct": round(100.0 * sum(outcomes) / seeds, 2),
        }

    return {
        "benchmark": "source_trust_calibration_component",
        "scope": "EvidenceTracker calibration and held-out claim selection only; no navigation or survival claim",
        "seeds": seeds,
        "signs_per_seed": 6,
        "calibration_signs_per_seed": 4,
        "heldout_signs_per_seed": 2,
        "truth_balance_per_seed": {"true": 3, "false": 3},
        "sources_per_seed": 2,
        "heldout_order_balance": dict(last_source_counts),
        "source_id_scheme": "opaque_per_seed_hex_identifiers",
        "opaque_source_id_examples": opaque_source_examples,
        "mean_trust": {
            "honest_source": round(sum(honest_trust) / seeds, 6),
            "deceptive_source": round(sum(deceptive_trust) / seeds, 6),
        },
        "policies": summary,
        "paired_tests": {
            "evidence_filter_vs_last_sign": _paired_sign_test(
                policies["evidence_filter"], policies["last_sign"]),
            "evidence_filter_vs_random_choice": _paired_sign_test(
                policies["evidence_filter"], policies["random_choice"]),
        },
        "diagnostics": {
            "honest_source_selected": honest_selected,
            "deceptive_source_rejected": deceptive_rejected,
        },
        "interpretation_guardrail": (
            "A pass validates source-trust calibration in this controlled component "
            "fixture only. It does not establish better pathfinding, energy management, "
            "hazard avoidance, or end-to-end NPC success."
        ),
    }



def run_stress_scenarios() -> Dict[str, object]:
    """Probe drift, 20% observation noise, and a previously unseen source."""
    source_drift = "source_7f3a"
    drift_store = BeliefStore(BudgetConfig(unbounded=True))
    step = 0
    drift_trace = []
    for index in range(10):
        supported = index < 6  # honest for six observations, then deceptive for four
        actual = "key" if supported else "hazard"
        _observe_claim(
            drift_store, step, (2, 2 + index * 2), (3, 2 + index * 2),
            "key", actual, source_drift
        )
        step += 2
        if index >= 6:
            drift_trace.append({
                "false_claim_index": index - 5,
                "trust_after_observation": round(
                    drift_store.get_source_trust(source_drift).trust_score, 6
                ),
            })

    first_below_threshold = next(
        (item["false_claim_index"] for item in drift_trace
         if item["trust_after_observation"] < 0.45), None
    )

    source_noise = "source_b2e1"
    noise_store = BeliefStore(BudgetConfig(unbounded=True))
    noise_outcomes = [True, True, False, True, True, True, False, True, True, True]
    for index, supported in enumerate(noise_outcomes):
        actual = "key" if supported else "hazard"
        _observe_claim(
            noise_store, index * 2, (5, 2 + index * 2), (6, 2 + index * 2),
            "key", actual, source_noise
        )

    unknown_store = BeliefStore(BudgetConfig(unbounded=True))
    unknown_source = "source_c9d4"
    _register_heldout(
        unknown_store, 20, (8, 8), (9, 8), "key", unknown_source
    )
    unknown_trust = unknown_store.get_source_trust(unknown_source).trust_score

    drift_trust = drift_store.get_source_trust(source_drift).trust_score
    noise_trust = noise_store.get_source_trust(source_noise).trust_score
    return {
        "scope": "EvidenceTracker stress diagnostics only; no NPC navigation",
        "drift": {
            "pattern": "6 verified true claims followed by 4 verified false claims",
            "final_trust": round(drift_trust, 6),
            "below_default_selection_threshold": drift_trust < 0.45,
            "trust_after_each_false_claim": drift_trace,
            "first_false_claim_below_threshold": first_below_threshold,
        },
        "noise_20_percent": {
            "pattern": "8 verified true claims and 2 verified false claims",
            "final_trust": round(noise_trust, 6),
            "below_default_selection_threshold": noise_trust < 0.45,
        },
        "unknown_source": {
            "pattern": "one unverified claim; no prior source history",
            "initial_trust": round(unknown_trust, 6),
            "below_default_selection_threshold": unknown_trust < 0.45,
        },
        "interpretation": (
            "These are diagnostic probes, not pass claims. A source below threshold "
            "is excluded by the default trust cutoff; the 20% noise case tests "
            "whether the current contradiction penalty is overly punitive."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=60)
    parser.add_argument("--json", default=None, help="optional output JSON path")
    args = parser.parse_args()
    result = run(args.seeds)
    result["stress_scenarios"] = run_stress_scenarios()
    rendered = json.dumps(result, indent=2, sort_keys=True)
    print(rendered)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")


if __name__ == "__main__":
    main()
