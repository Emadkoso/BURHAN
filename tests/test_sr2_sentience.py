"""SR-2 checkpoint restore test for SENTIENCE only.

The test compares a live control brain with a fresh NPCBrain restored from a
JSON checkpoint, then applies the exact same continuation suffix. All behavioral
state, including logical ticks and sequences, is compared exactly. Only wall-clock
diagnostic fields are omitted after Schema v3 removes them from engine behavior.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
import hashlib
import json

from burhan import NPCBrain, WorldObservation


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


_WALL_CLOCK_DIAGNOSTIC_FIELDS = {
    "created_at", "evaluated_at", "finished_at", "ingested_at",
    "observed_at", "recorded_at", "started_at", "superseded_at",
    "updated_at",
}


def _recompute_logical_cycle_chain(journal):
    if not isinstance(journal, dict) or not isinstance(journal.get("events"), list):
        return journal
    out = dict(journal)
    prev_hash = journal.get("anchor_hash", "0" * 64)
    events = []
    for ev in journal["events"]:
        if not isinstance(ev, dict):
            events.append(ev)
            continue
        body = {
            k: v for k, v in ev.items()
            if k not in {"recorded_at", "event_hash", "previous_hash"}
        }
        body["previous_hash"] = prev_hash
        digest = hashlib.sha256(
            json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        ).hexdigest()
        body["event_hash"] = digest
        prev_hash = digest
        events.append(body)
    out["events"] = events
    return out


def _without_wall_clock_diagnostics(value):
    """Schema v3 makes these timestamps diagnostic-only; logical fields stay exact."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in _WALL_CLOCK_DIAGNOSTIC_FIELDS:
                continue
            cleaned = _without_wall_clock_diagnostics(item)
            if isinstance(key, str) and key.startswith("cognitive_cycle_v1:"):
                cleaned = _recompute_logical_cycle_chain(cleaned)
            out[key] = cleaned
        return out
    if isinstance(value, list):
        return [_without_wall_clock_diagnostics(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_without_wall_clock_diagnostics(item) for item in value)
    return value


def _runtime_state(brain: NPCBrain) -> dict:
    anti = brain.anti_stuck
    nav = brain.navigator
    pending = brain.prediction.pending
    return _without_wall_clock_diagnostics({
        "serialized": brain.to_dict(),
        "rng_state": brain.rng.getstate(),
        "episode_false_trust": brain._episode_false_trust,
        "last_evidence_assessment": deepcopy(brain._last_evidence_assessment),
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
    })


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _diff(left, right, path="$"):
    if type(left) is not type(right):
        return [{"path": path, "expected_type": type(left).__name__, "actual_type": type(right).__name__}]
    if isinstance(left, dict):
        differences = []
        for key in sorted(set(left) | set(right)):
            if key not in left or key not in right:
                differences.append({"path": f"{path}.{key}", "expected_present": key in left, "actual_present": key in right})
            else:
                differences.extend(_diff(left[key], right[key], f"{path}.{key}"))
        return differences
    if isinstance(left, list):
        differences = []
        if len(left) != len(right):
            differences.append({"path": f"{path}.length", "expected": len(left), "actual": len(right)})
        for index, (a, b) in enumerate(zip(left, right)):
            differences.extend(_diff(a, b, f"{path}[{index}]"))
        return differences
    return [] if left == right else [{"path": path, "expected": left, "actual": right}]


def test_sentience_sr2_restore_into_fresh_brain_then_continue_exactly():
    seed = 0x5E17
    control = NPCBrain(ticks_per_game_day=86400, seed=seed)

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
    # a real mismatch. Schema v3 logical tick/sequence fields are compared exactly;
    # only wall-clock diagnostic fields are excluded after removal from behavior.
    pre_restore_expected = _runtime_state(control)
    pre_restore_actual = _runtime_state(restored)
    pre_diff = _diff(pre_restore_expected, pre_restore_actual)
    assert not pre_diff, (
        "SR-2 checkpoint restore mismatch before suffix: "
        + json.dumps(pre_diff[:100], sort_keys=True)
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

    # Regression assertions: restored coordinator & evidence kernel must bind to restored TII.
    assert restored.cognitive_cycle.memory is restored.tii
    assert restored.cognitive_cycle.evidence_kernel.memory is restored.tii
    assert restored.evidence_kernel is restored.cognitive_cycle.evidence_kernel
    assert control.cognitive_cycle.verify_cycle_journal() is True
    assert restored.cognitive_cycle.verify_cycle_journal() is True
    cycle_events = restored.to_dict()["tii"]["working_memory"]["cognitive_cycle_v1:npc:npc-default"]["events"]
    assert len(cycle_events) == 23
    assert [ev["sequence"] for ev in cycle_events] == list(range(1, 24))

    expected = _runtime_state(control)
    actual = _runtime_state(restored)
    final_diff = _diff(expected, actual)
    assert not final_diff, (
        "SR-2 continuation mismatch after identical suffix: "
        + json.dumps(final_diff[:100], sort_keys=True)
    )
