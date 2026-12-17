from sentience.brain import NPCBrain, Subgoal
from sentience.types import ActionType, CellPerception, TileType, WorldObservation


def observation(step=1, position=(1, 1), energy=100.0, has_key=False, event=""):
    return WorldObservation(
        step=step,
        position=position,
        energy=energy,
        max_energy=100.0,
        visible_cells=[],
        last_action_event=event,
        active_goal=None,
        has_key=has_key,
    )


def add_known_objectives(brain, key=(2, 1), door=(3, 1), goal=(4, 1)):
    cells = [
        CellPerception(x=key[0], y=key[1], tile_type=TileType.KEY.value),
        CellPerception(x=door[0], y=door[1], tile_type=TileType.DOOR.value),
        CellPerception(x=goal[0], y=goal[1], tile_type=TileType.GOAL.value),
    ]
    brain.beliefs.update_from_observation(1, cells)


def test_dignity_triggers_at_five_energy():
    brain = NPCBrain(ticks_per_game_day=86400)
    assert brain._dignity_triggered(observation(energy=5.0))


def test_dignity_triggers_when_energy_low_and_cache_ceiling_near():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.special_coords[TileType.CACHE.value].update(
        {(10, 10), (11, 10), (12, 10), (13, 10), (14, 10)}
    )
    assert brain._dignity_triggered(observation(energy=10.0))


def test_dignity_triggers_when_no_frontier_is_reachable():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=1, y=0, tile_type=TileType.WALL.value),
            CellPerception(x=1, y=2, tile_type=TileType.WALL.value),
            CellPerception(x=0, y=1, tile_type=TileType.WALL.value),
            CellPerception(x=2, y=1, tile_type=TileType.WALL.value),
        ],
    )
    assert brain._dignity_triggered(observation(energy=10.0))


def test_dignity_prioritizes_key_before_door_and_goal():
    brain = NPCBrain(ticks_per_game_day=86400)
    add_known_objectives(brain, key=(2, 1), door=(10, 1), goal=(15, 1))
    kind, target, reason, final_win = brain._dignity_action(observation(energy=5.0))
    assert (kind, target, reason, final_win) == (
        "key", (2, 1), "dignity_toward_key", False
    )


def test_dignity_attempts_final_win_when_full_sequence_fits_two_step_margin():
    brain = NPCBrain(ticks_per_game_day=86400)
    add_known_objectives(brain)
    kind, target, reason, final_win = brain._dignity_action(observation(energy=5.0))
    assert (kind, target, reason, final_win) == (
        "key", (2, 1), "final_win_attempt", True
    )


def test_dignity_with_key_prioritizes_door_then_goal():
    brain = NPCBrain(ticks_per_game_day=86400)
    add_known_objectives(brain, key=(2, 1), door=(8, 1), goal=(9, 1))
    kind, target, reason, final_win = brain._dignity_action(
        observation(energy=5.0, has_key=True)
    )
    assert kind == "door"
    assert target == (8, 1)
    assert reason == "dignity_toward_door"
    assert final_win is False


def test_dignity_bypasses_goal_thrash_lock_for_meaningful_objective():
    brain = NPCBrain(ticks_per_game_day=86400)
    add_known_objectives(brain)
    brain._active_goal = Subgoal("frontier", (10, 10), 1, 1)
    brain._active_destination = (10, 10)
    brain._active_subgoal = "frontier"
    brain._goal_lock_until = 50
    kind, target = brain._update_active_goal(observation(step=2, energy=5.0), {})
    assert (kind, target) == ("key", (2, 1))
    assert brain._dignity_active is True
    assert brain._goal_thrash_lock_active is False


def test_dignity_never_waits_when_a_legal_safe_move_exists():
    brain = NPCBrain(ticks_per_game_day=86400)
    obs = observation(energy=5.0)
    brain._dignity_active = True
    brain._dignity_reason = "dignity_last_step"
    command = brain._build_command(
        ActionType.WAIT,
        None,
        "planner_wait",
        False,
        "TEST",
        0,
        "frontier",
        False,
        0.0,
        obs,
    )
    assert command.action != ActionType.WAIT
    assert command.intent_reason == "dignity_last_step"
