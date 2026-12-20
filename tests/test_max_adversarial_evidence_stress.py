"""Deterministic adversarial stress tests for the evidence and belief budget core.

This is deliberately a hostile-input test, not a product benchmark. It checks
boundedness, bookkeeping invariants, expiry, contradiction handling and replay.
"""
from __future__ import annotations

import json
import random

from burhan.beliefs import BeliefStore, EvidenceTracker
from burhan.types import BudgetConfig, CellPerception, SignClaim


def _pending_count(tracker: EvidenceTracker) -> int:
    return sum(len(claims) for claims in tracker.pending_claims.values())


def _snapshot(tracker: EvidenceTracker) -> dict:
    return {
        "pending": [
            {
                "coord": list(coord),
                "claims": [
                    [claim.claimed_kind, claim.source_id, claim.step_received]
                    for claim in claims
                ],
            }
            for coord, claims in sorted(tracker.pending_claims.items())
        ],
        "sources": {
            source_id: [
                source.trust_score,
                source.claims_made,
                source.claims_supported,
                source.claims_contradicted,
            ]
            for source_id, source in sorted(tracker.sources.items())
        },
        "counters": [
            tracker.deceptions_detected,
            tracker.deceptions_encountered,
            tracker.false_trust_events,
            tracker.stale_claims_expired,
            tracker._total_pending_count,
        ],
    }


def _run_hostile_trace(seed: int) -> dict:
    rng = random.Random(seed)
    tracker = EvidenceTracker(max_pending_claims=127, claim_max_age_steps=64)
    for step in range(20_000):
        operation = rng.randrange(100)
        source = f"source-{rng.randrange(32)}"
        coord = (rng.randrange(-64, 64), rng.randrange(-64, 64))
        if operation < 72:
            tracker.register_claim(
                SignClaim(kind=("hazard" if rng.randrange(2) else "empty"), x=coord[0], y=coord[1]),
                source_id=source,
                step=step,
            )
        elif operation < 86:
            tracker.prune_stale_claims(step)
        else:
            tracker.verify_against_observation(
                CellPerception(x=coord[0], y=coord[1], tile_type=("empty" if rng.randrange(2) else "hazard")),
                current_step=step,
            )

        # Check invariants after every adversarial operation, not only at the end.
        assert tracker._total_pending_count == _pending_count(tracker)
        assert 0 <= tracker._total_pending_count <= 127
        assert all(0.02 <= source_record.trust_score <= 0.98 for source_record in tracker.sources.values())
        assert all(len(claims) > 0 for claims in tracker.pending_claims.values())

    tracker.prune_stale_claims(20_000 + 65)
    assert tracker._total_pending_count == _pending_count(tracker)
    assert tracker._total_pending_count == 0
    return _snapshot(tracker)


def test_20k_hostile_evidence_operations_are_bounded_and_replay_exactly():
    first = _run_hostile_trace(0xC0FFEE)
    second = _run_hostile_trace(0xC0FFEE)
    assert json.dumps(first, sort_keys=True, separators=(",", ":"), allow_nan=False) == json.dumps(
        second, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def test_duplicate_claim_flood_does_not_exceed_pending_capacity():
    tracker = EvidenceTracker(max_pending_claims=8, claim_max_age_steps=100)
    for step in range(10_000):
        tracker.register_claim(SignClaim(kind="hazard", x=4, y=9), "same-source", step)

    assert tracker._total_pending_count == 1
    assert len(tracker.pending_claims[(4, 9)]) == 1
    assert tracker.pending_claims[(4, 9)][0].step_received == 9_999
    assert tracker.get_source("same-source").claims_made == 10_000


def test_4096_unique_claims_obey_eviction_and_stale_expiry():
    cap = 257
    tracker = EvidenceTracker(max_pending_claims=cap, claim_max_age_steps=100)
    for step in range(4_096):
        tracker.register_claim(
            SignClaim(kind="hazard", x=step, y=-step),
            source_id=f"witness-{step % 19}",
            step=step,
        )

    assert tracker._total_pending_count == cap
    assert _pending_count(tracker) == cap
    # The oldest claims must have been evicted first.
    assert (0, 0) not in tracker.pending_claims
    assert (4_095, -4_095) in tracker.pending_claims

    # Verify every retained claim against contradictory direct evidence.
    evictions_before_verification = tracker.stale_claims_expired
    for coord in list(tracker.pending_claims):
        tracker.verify_against_observation(
            CellPerception(x=coord[0], y=coord[1], tile_type="empty"),
            current_step=4_096,
        )

    verification_expiries = tracker.stale_claims_expired - evictions_before_verification
    assert tracker._total_pending_count == 0
    assert _pending_count(tracker) == 0
    assert tracker.deceptions_encountered + verification_expiries == cap
    assert all(0.02 <= source.trust_score <= 0.98 for source in tracker.sources.values())


def test_belief_update_budget_drops_excess_input_without_exceeding_per_tick_limit():
    budget = BudgetConfig(
        max_belief_updates_per_tick=7,
        max_belief_size=64,
        max_pending_claims=16,
        claim_max_age_steps=20,
    )
    store = BeliefStore(budget)
    hostile_batch = [
        CellPerception(x=index, y=0, tile_type="empty")
        for index in range(2_000)
    ]

    result = store.update_from_observation(step=1, visible_cells=hostile_batch)

    assert result["updates_applied"] == 7
    assert store.total_updates_applied == 7
    assert store.total_updates_dropped_by_budget == 1_993
    assert len(store.cells) == 7
    assert len(store.cells) <= budget.max_belief_updates_per_tick


def test_32_interleaved_npc_brains_keep_evidence_and_runtime_state_isolated():
    import math

    from burhan import NPCBrain, WorldObservation
    from burhan.types import BudgetConfig

    actor_count = 32
    ticks_per_actor = 256
    brains = [
        NPCBrain(
            ticks_per_game_day=86_400,
            seed=10_000 + actor_id,
            budget=BudgetConfig(
                max_nodes_expanded_per_tick=64,
                max_belief_updates_per_tick=16,
                max_belief_size=128,
                max_pending_claims=16,
                claim_max_age_steps=100,
            ),
        )
        for actor_id in range(actor_count)
    ]

    # Interleave every actor on every logical tick. Each NPC receives one
    # unique false report, one direct correction, then a long blocked-motion
    # suffix that exercises prediction, planning, homeostasis and anti-stuck.
    for step in range(1, ticks_per_actor + 1):
        for actor_id, brain in enumerate(brains):
            coord = (actor_id + 10, actor_id % 5)
            source_id = f"witness-{actor_id}"
            if step == 1:
                visible = [
                    CellPerception(
                        x=coord[0],
                        y=coord[1],
                        tile_type="sign",
                        sign_claim=SignClaim(kind="hazard", x=coord[0], y=coord[1]),
                        sign_source=source_id,
                    )
                ]
            elif step == 2:
                visible = [
                    CellPerception(x=coord[0], y=coord[1], tile_type="empty")
                ]
            else:
                visible = []

            observation = WorldObservation(
                step=step,
                position=(0, 0),
                energy=max(1.0, 100.0 - step * 0.15),
                max_energy=100.0,
                visible_cells=visible,
                last_action_event="blocked" if step >= 3 else "none",
                active_goal=(actor_id + 8, 0),
                scenario_name=f"max-stress-npc-{actor_id}",
            )
            command = brain.step(observation)
            assert math.isfinite(command.confidence)
            assert math.isfinite(command.tick_time_ms)
            assert brain.total_ticks == step
            assert len(brain.beliefs.cells) <= 128
            assert set(brain.beliefs.evidence.sources) <= {source_id}

    for actor_id, brain in enumerate(brains):
        source_id = f"witness-{actor_id}"
        coord = (actor_id + 10, actor_id % 5)
        assert brain.beliefs.evidence.deceptions_encountered == 1
        source = brain.beliefs.evidence.sources[source_id]
        assert source.claims_contradicted == 1
        # Exactly one contradiction must produce the documented v2.0.0
        # global Beta state and confidence-adjusted trust score.
        assert (round(source.alpha, 12), round(source.beta, 12), source.n_obs) == (0.85, 3.431, 1)
        assert round(source.trust_score, 12) == 0.324758623375
        assert round(brain.beliefs.get_trust(source_id, "hazard"), 12) == 0.324758623375
        assert brain.beliefs.cells[coord].tile_type == "empty"
        assert brain.total_ticks == ticks_per_actor
