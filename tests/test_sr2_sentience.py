"""SR-2 checkpoint restore test for SENTIENCE only.

The test compares a live control brain with a fresh NPCBrain restored from a
JSON checkpoint, then applies the exact same continuation suffix. No state
normalization is permitted: runtime state omitted from to_dict is compared
explicitly so the test cannot pass by comparing only the serialized subset.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
import json

from sentience import NPCBrain, WorldObservation


def _observation(step: int, position=(0, 0), event="blocked", energy=100.0):
    return WorldObservation(
        step=step,
        position=position,
        energy=energy,
        max_energy=100.0,
        visible_cells=[],
        last_action_event=event,
        last_damage=0.0,
        active_goal=(4, 0),
        has_key=False,
        goal_reached=False,
        scenario_name="sr2-sentience-v1",
    )


def _runtime_state(brain: NPCBrain) -> dict:
    anti = brain.anti_stuck
    nav = brain.navigator
    pending = brain.prediction.pending
    return {
        "serialized": brain.to_dict(),
        "anti_stuck": {
            "stall_threshold": anti.stall_threshold,
            "oscillation_window": anti.oscillation_window,
            "history": [list(p) for p in anti.history],
            "blocked_streak": anti.blocked_streak,
            "path_fail_streak": anti.path_fail_streak,
            "blacklist": [
                [list(coord), expiry]
                for coord, expiry in sorted(anti.blacklist.items())
            ],
            "stuck_events": anti.stuck_events,
            "escape_attempts": anti.escape_attempts,
            "escape_successes": anti.escape_successes,
            "active_escape_start_pos": (
                list(anti._active_escape_start_pos)
                if anti._active_escape_start_pos is not None else None
            ),
            "active_escape_step": anti._active_escape_step,
        },
        "navigator": {
            "cached_path": (
                [list(p) for p in nav.cached_path]
                if nav.cached_path is not None else None
            ),
            "cached_index": [
                [list(coord), index]
                for coord, index in sorted(nav._cached_index.items())
            ],
            "cached_goal": list(nav.cached_goal) if nav.cached_goal is not None else None,
            "last_plan_step": nav.last_plan_step,
            "replans_per_episode": nav.replans_per_episode,
            "info_loss_decisions": nav.info_loss_decisions,
            "total_nodes_expanded": nav.total_nodes_expanded,
        },
        "meta": {
            "consecutive_astar_failures": brain.meta.consecutive_astar_failures,
            "total_interventions": brain.meta.total_interventions,
        },
        "prediction_runtime": {
            "pending": asdict(pending) if pending is not None else None,
            "adjustments_this_episode": dict(sorted(brain.prediction.adjustments_this_episode.items())),
            "errors_history": [asdict(item) for item in brain.prediction.errors_history],
        },
        "timing_history": {
            "last_tick_time_ms": brain.last_tick_time_ms,
            "tick_times_ms": list(brain.tick_times_ms),
        },
    }


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def test_sentience_sr2_restore_into_fresh_brain_then_continue_exactly():
    seed = 0x5E17
    control = NPCBrain(seed=seed)

    # Prefix deliberately exercises blocked/stuck recovery, navigation cache,
    # prediction bookkeeping, and meta-monitor counters before checkpointing.
    prefix = [
        _observation(1, event="blocked"),
        _observation(2, event="blocked"),
        _observation(3, event="blocked"),
        _observation(4, event="blocked", energy=96.0),
    ]
    for item in prefix:
        control.step(item)

    checkpoint = json.loads(json.dumps(control.to_dict(), sort_keys=True))
    restored = NPCBrain.from_dict(deepcopy(checkpoint))

    # Verify restore itself before continuation. Any omitted runtime state is
    # a real mismatch; timestamps are not normalized because NPCBrain snapshots
    # contain no wall-clock timestamp fields.
    pre_restore_expected = _runtime_state(control)
    pre_restore_actual = _runtime_state(restored)
    assert _canonical(pre_restore_actual) == _canonical(pre_restore_expected), (
        "SR-2 checkpoint restore mismatch before suffix. "
        "Fields omitted or changed by NPCBrain.to_dict/from_dict are visible "
        "in the structured state diff."
    )

    suffix = [
        _observation(5, position=(0, 0), event="blocked", energy=94.0),
        _observation(6, position=(1, 0), event="moved", energy=93.0),
        _observation(7, position=(2, 0), event="moved", energy=92.0),
        _observation(8, position=(3, 0), event="moved", energy=91.0),
    ]
    for item in suffix:
        control.step(deepcopy(item))
        restored.step(deepcopy(item))

    expected = _runtime_state(control)
    actual = _runtime_state(restored)
    assert _canonical(actual) == _canonical(expected), (
        "SR-2 continuation mismatch after identical suffix. "
        "Compare serialized cognitive state and all explicitly captured "
        "runtime subsystems; no behavioral fields may be normalized."
    )
