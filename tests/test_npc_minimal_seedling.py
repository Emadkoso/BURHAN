from sentience.brain import NPCBrain
from sentience.types import ActionType, CellPerception, TileType, WorldObservation


def obs(step=1, position=(1, 1), energy=100.0, has_key=False, event=""):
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


def add_objectives(brain, key=(2, 1), door=(10, 1), goal=(15, 1)):
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=key[0], y=key[1], tile_type=TileType.KEY.value),
            CellPerception(x=door[0], y=door[1], tile_type=TileType.DOOR.value),
            CellPerception(x=goal[0], y=goal[1], tile_type=TileType.GOAL.value),
        ],
    )


def test_minimal_architecture_has_no_goal_commitment_or_rvk_controller():
    brain = NPCBrain(ticks_per_game_day=86400)
    assert not hasattr(brain, "_active_goal")
    assert not hasattr(brain, "_rvk_select_subgoal")
    assert not hasattr(brain.navigator, "safe_distance")


def test_minimal_seedling_dignity_triggers_at_five_energy():
    brain = NPCBrain(ticks_per_game_day=86400)
    assert brain._dignity_triggered(obs(energy=5.0))


def test_minimal_seedling_dignity_prioritizes_key():
    brain = NPCBrain(ticks_per_game_day=86400)
    add_objectives(brain)
    kind, target, reason, final_win = brain._dignity_action(obs(energy=5.0))
    assert (kind, target, reason, final_win) == (
        "key", (2, 1), "dignity_toward_key", False
    )


def test_minimal_seedling_final_win_attempt_uses_two_step_margin():
    brain = NPCBrain(ticks_per_game_day=86400)
    add_objectives(brain, key=(2, 1), door=(3, 1), goal=(4, 1))
    kind, target, reason, final_win = brain._dignity_action(obs(energy=5.0))
    assert (kind, target, reason, final_win) == (
        "key", (2, 1), "final_win_attempt", True
    )


def test_minimal_seedling_gamble_uses_bounded_safe_frontier():
    brain = NPCBrain(ticks_per_game_day=86400)
    kind, target = brain._select_subgoal(obs(energy=20.0))
    assert kind == "frontier"
    assert target is not None
    assert brain._gamble_active is True
    assert brain._gamble_burst_remaining == 3


def test_minimal_dignity_bypasses_goal_by_selecting_known_task_target():
    brain = NPCBrain(ticks_per_game_day=86400)
    add_objectives(brain)
    kind, target = brain._select_subgoal(obs(step=2, energy=5.0))
    assert (kind, target) == ("key", (2, 1))
    assert brain._dignity_active is True
    assert brain._dignity_reason == "dignity_toward_key"


def test_minimal_dignity_never_waits_when_safe_move_exists():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain._dignity_active = True
    brain._dignity_reason = "dignity_last_step"
    command = brain._build_command(
        ActionType.WAIT, None, "planner_wait", False, "TEST", 0,
        "frontier", False, 0.0, obs(energy=5.0),
    )
    assert command.action != ActionType.WAIT
    assert command.intent_reason == "dignity_last_step"
