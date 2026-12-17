from sentience.brain import NPCBrain
from sentience.prediction import PredictionEngine
from sentience.types import ActionType, BudgetConfig, CellPerception, TileType, WorldObservation


def test_default_learned_hazard_cost_matches_15_damage_scenario():
    assert PredictionEngine().learned_hazard_cost == 15.0


def test_internal_subgoal_uses_known_door_after_key_when_goal_is_hidden():
    brain = NPCBrain(
        ticks_per_game_day=86400,
        seed=7,
        budget=BudgetConfig(max_nodes_expanded_per_tick=200),
    )
    brain.beliefs.update_from_observation(
        1,
        [CellPerception(x=8, y=8, tile_type=TileType.DOOR.value)],
    )
    obs = WorldObservation(
        step=1,
        position=(2, 2),
        energy=100.0,
        max_energy=100.0,
        visible_cells=[],
        active_goal=None,
        has_key=True,
    )

    name, target = brain._select_subgoal(obs)
    assert name == "door"
    assert target == (8, 8)



def _observation(step=1, position=(1, 1), energy=100.0, visible_cells=None, **kwargs):
    return WorldObservation(
        step=step,
        position=position,
        energy=energy,
        max_energy=100.0,
        visible_cells=visible_cells or [],
        **kwargs,
    )


def test_visible_hazards_are_registered_before_decision():
    brain = NPCBrain(ticks_per_game_day=86400)
    obs = _observation(
        visible_cells=[CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value)],
    )
    brain._register_visible_hazards(obs)
    assert (2, 1) in brain.known_hazard_cells
    assert brain.beliefs.get((2, 1)).tile_type == TileType.HAZARD.value
    assert brain.safety_blocked((2, 1), has_key=False, energy=100.0)


def test_hazard_damage_feedback_persists_under_fog():
    brain = NPCBrain(ticks_per_game_day=86400)
    obs = _observation(
        position=(4, 4),
        last_action_event="hazard",
        last_damage=15.0,
    )
    brain._register_visible_hazards(obs)
    assert (4, 4) in brain.known_hazard_cells
    assert brain.beliefs.get((4, 4)).observed_damage == 15.0


def test_safety_gate_redirects_known_hazard_to_safe_neighbor():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value),
            CellPerception(x=1, y=0, tile_type=TileType.EMPTY.value),
            CellPerception(x=1, y=2, tile_type=TileType.WALL.value),
            CellPerception(x=0, y=1, tile_type=TileType.WALL.value),
        ],
    )
    brain._register_visible_hazards(_observation())
    action, target, reason, algorithm, chosen = brain._safety_guard_action(
        ActionType.MOVE_E, (5, 1), "plan_to_goal", "A*", _observation(),
        final_destination=(5, 1),
    )
    assert action == ActionType.MOVE_N
    assert target == (1, 0)
    assert chosen == (1, 0)
    assert reason.endswith("safe_astar_redirect")
    assert "SAFE_ASTAR" in algorithm


def test_forced_hazard_crossing_is_logged_only_when_energy_and_progress_allow():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value, hazard_damage=15.0),
            CellPerception(x=1, y=0, tile_type=TileType.WALL.value),
            CellPerception(x=1, y=2, tile_type=TileType.WALL.value),
            CellPerception(x=0, y=1, tile_type=TileType.WALL.value),
        ],
    )
    brain._register_visible_hazards(_observation())
    obs = _observation()
    action, target, reason, algorithm, chosen = brain._safety_guard_action(
        ActionType.MOVE_E, (5, 1), "plan_to_goal", "A*", obs,
        final_destination=(5, 1),
    )
    assert action == ActionType.MOVE_E
    assert reason == "forced_hazard_crossing"
    assert "AUDITED_ESCAPE" in algorithm
    assert chosen == (2, 1)


def test_forced_hazard_crossing_is_denied_without_energy_reserve():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value, hazard_damage=15.0),
            CellPerception(x=1, y=0, tile_type=TileType.WALL.value),
            CellPerception(x=1, y=2, tile_type=TileType.WALL.value),
            CellPerception(x=0, y=1, tile_type=TileType.WALL.value),
        ],
    )
    brain._register_visible_hazards(_observation())
    obs = _observation(energy=40.0)
    action, target, reason, algorithm, chosen = brain._safety_guard_action(
        ActionType.MOVE_E, (5, 1), "plan_to_goal", "A*", obs,
        final_destination=(5, 1),
    )
    assert action == ActionType.WAIT
    assert reason == "safety_hold_no_safe_escape"
    assert chosen == (1, 1)



def test_goal_contextual_safety_gate_routes_around_hazard_to_final_destination():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value, hazard_damage=15.0)],
    )
    brain._register_visible_hazards(_observation())
    brain._active_destination = (3, 3)
    brain._active_subgoal = "frontier"
    obs = _observation(position=(1, 1))
    action, target, reason, algorithm, chosen = brain._safety_guard_action(
        ActionType.MOVE_E, (2, 1), "explore_unknown_frontier", "BFS", obs,
        final_destination=(3, 3),
    )
    assert chosen != (1, 1)
    assert chosen != (2, 1)
    assert reason.endswith("safe_astar_redirect")
    assert algorithm.endswith("SAFE_ASTAR")
    assert brain._last_safe_astar_redirected is True


def test_navigator_block_hazards_treats_known_hazard_as_impassable():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1,
        [
            CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value),
            CellPerception(x=1, y=1, tile_type=TileType.EMPTY.value),
            CellPerception(x=3, y=1, tile_type=TileType.EMPTY.value),
        ],
    )
    result = brain.navigator.plan(
        start=(1, 1), goal=(3, 1), belief_store=brain.beliefs, step=1,
        force_replan=True, block_hazards=True,
    )
    assert result.path is not None
    assert (2, 1) not in result.path



def test_goal_commitment_does_not_reselect_between_world_events(monkeypatch):
    brain = NPCBrain(ticks_per_game_day=86400, seed=11)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=8, y=8, tile_type=TileType.KEY.value)]
    )
    obs = _observation(step=1, position=(1, 1))
    kind, cell = brain._update_active_goal(obs, {})
    assert (kind, cell) == ("key", (8, 8))
    committed = brain._active_goal
    brain._goal_changed_this_tick = False  # next tick begins with per-tick trace state reset

    def unexpected_selection(_obs):
        raise AssertionError("_select_subgoal must not run without a goal event")

    monkeypatch.setattr(brain, "_select_subgoal", unexpected_selection)
    next_kind, next_cell = brain._update_active_goal(
        _observation(step=2, position=(2, 1)), {}
    )
    assert (next_kind, next_cell) == ("key", (8, 8))
    assert brain._active_goal == committed
    assert brain._goal_changed_this_tick is False


def test_goal_hysteresis_rejects_same_priority_switch_under_four_steps():
    brain = NPCBrain(ticks_per_game_day=86400, seed=12)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=8, y=8, tile_type=TileType.KEY.value)]
    )
    brain._active_goal = type("Goal", (), {
        "kind": "key", "cell": (9, 8), "priority": 4, "set_at_step": 1
    })()
    brain._active_destination = (9, 8)
    brain._active_subgoal = "key"
    kind, cell = brain._update_active_goal(
        _observation(step=2, position=(1, 1), last_action_event="wall_shift"),
        {"existing_map_changes": 1},
    )
    assert (kind, cell) == ("key", (9, 8))
    assert brain._switch_rejected_reason == "hysteresis_insufficient_priority_or_cost_gain"


def test_goal_thrash_lock_rejects_non_emergency_switch():
    brain = NPCBrain(ticks_per_game_day=86400, seed=13)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=8, y=8, tile_type=TileType.KEY.value)]
    )
    brain._active_goal = type("Goal", (), {
        "kind": "frontier", "cell": (8, 8), "priority": 1, "set_at_step": 1
    })()
    brain._active_destination = (8, 8)
    brain._active_subgoal = "frontier"
    brain._goal_switch_steps.extend([1, 4, 7])
    brain._goal_lock_until = 30
    kind, cell = brain._update_active_goal(
        _observation(step=10, position=(1, 1), last_action_event="wall_shift"),
        {"existing_map_changes": 1},
    )
    assert (kind, cell) == ("frontier", (8, 8))
    assert brain._switch_rejected_reason == "goal_thrash_lock"
    assert brain._goal_thrash_lock_active is True


def test_belief_map_version_changes_only_when_known_map_changes():
    brain = NPCBrain(ticks_per_game_day=86400)
    first = [CellPerception(x=2, y=2, tile_type=TileType.EMPTY.value)]
    brain.beliefs.update_from_observation(1, first)
    version = brain.beliefs.map_version
    brain.beliefs.update_from_observation(2, first)
    assert brain.beliefs.map_version == version
    brain.beliefs.update_from_observation(
        3, [CellPerception(x=2, y=2, tile_type=TileType.WALL.value)]
    )
    assert brain.beliefs.map_version == version + 1


def test_safe_distance_routes_around_known_hazard_and_unknown_costs_one():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=2, y=1, tile_type=TileType.HAZARD.value)]
    )
    distance = brain.navigator.safe_distance(
        (1, 1), (3, 1), brain.beliefs, has_key=False
    )
    assert distance == 4


def test_resource_viability_rejects_unreachable_far_cache_at_low_energy():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=4, y=4, tile_type=TileType.CACHE.value)]
    )
    obs = _observation(step=1, position=(27, 6), energy=24.0)
    kind, target = brain._rvk_select_subgoal(obs)
    assert kind == "frontier"
    assert target != (4, 4)
    assert brain._cache_feasible is False
    assert brain._resource_strategy == "GAMBLE"
    assert brain._gamble_active is True


def test_resource_viability_prioritizes_reachable_cache_by_safe_distance():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1, [
            CellPerception(x=3, y=1, tile_type=TileType.CACHE.value),
            CellPerception(x=7, y=1, tile_type=TileType.CACHE.value),
        ]
    )
    obs = _observation(step=1, position=(1, 1), energy=50.0)
    kind, target = brain._rvk_select_subgoal(obs)
    assert kind == "cache"
    assert target == (3, 1)
    assert brain._resource_strategy == "SURVIVE_CACHE"


def test_resource_viability_uses_win_first_when_goal_fits_reserve():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=5, y=1, tile_type=TileType.GOAL.value)]
    )
    obs = _observation(step=1, position=(1, 1), energy=100.0, has_key=True)
    kind, target = brain._rvk_select_subgoal(obs)
    assert (kind, target) == ("goal", (5, 1))
    assert brain._resource_strategy == "WIN"
    assert brain._win_feasible is True


def test_resource_viability_does_not_commit_to_far_cache_even_on_initial_selection():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=4, y=4, tile_type=TileType.CACHE.value)]
    )
    kind, target = brain._update_active_goal(
        _observation(step=1, position=(27, 6), energy=24.0), {}
    )
    assert brain._active_goal is not None
    assert brain._active_goal.kind == "frontier"
    assert brain._active_goal.cell != (4, 4)
    assert target != (4, 4)
    assert kind == "frontier"
    assert brain._switch_rejected_reason is None


def test_viability_loss_invalidates_commitment_even_during_goal_lock():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=4, y=4, tile_type=TileType.CACHE.value)]
    )
    brain._active_goal = type("Goal", (), {
        "kind": "cache", "cell": (4, 4), "priority": 5, "set_at_step": 1
    })()
    brain._active_destination = (4, 4)
    brain._active_subgoal = "cache"
    brain._goal_lock_until = 100
    brain._last_viability_check_step = 0
    brain._update_active_goal(
        _observation(step=5, position=(27, 6), energy=24.0), {}
    )
    assert brain._active_goal is not None
    assert brain._active_goal.kind == "frontier"
    assert brain._viability_lost_reason == "viability_lost"



def test_rvk_uses_soft_reserve_when_no_reachable_cache_exists():
    brain = NPCBrain(ticks_per_game_day=86400)
    obs = _observation(position=(1, 1), energy=15.0)
    reserve, available, caches = brain._rvk_metrics(obs)
    assert caches == []
    assert reserve == 5.0
    assert available == 10.0


def test_survival_bet_activates_when_frontier_is_outside_soft_reserve():
    brain = NPCBrain(ticks_per_game_day=86400, seed=21)
    # A walled known corridor ends at an unknown frontier 13 steps away.
    cells = [CellPerception(x=x, y=1, tile_type=TileType.EMPTY.value) for x in range(2, 14)]
    cells.extend(
        CellPerception(x=x, y=y, tile_type=TileType.WALL.value)
        for x in range(0, 15) for y in (0, 2)
    )
    cells.append(CellPerception(x=0, y=1, tile_type=TileType.WALL.value))
    brain.beliefs.update_from_observation(1, cells)
    kind, target = brain._rvk_select_subgoal(
        _observation(step=1, position=(1, 1), energy=15.0)
    )
    assert kind == "frontier"
    assert target is not None
    assert brain._gamble_active is True
    assert brain._resource_strategy == "GAMBLE"
    assert brain._resource_reserve == 1.0
    assert brain._gamble_burst_remaining == 3


def test_survival_bet_never_selects_known_hazard_frontier():
    brain = NPCBrain(ticks_per_game_day=86400, seed=22)
    cells = [CellPerception(x=x, y=1, tile_type=TileType.EMPTY.value) for x in range(2, 14)]
    cells.append(CellPerception(x=14, y=1, tile_type=TileType.HAZARD.value))
    brain.beliefs.update_from_observation(1, cells)
    candidates = brain._gamble_frontier_candidates(
        _observation(step=1, position=(1, 1), energy=20.0)
    )
    assert candidates
    assert all(not brain._is_known_hazard(item[2]) for item in candidates)


def test_anti_freeze_forces_safe_move_when_wait_would_be_emitted():
    brain = NPCBrain(ticks_per_game_day=86400)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=1, y=0, tile_type=TileType.EMPTY.value)]
    )
    obs = _observation(step=1, position=(1, 1), energy=15.0)
    cmd = brain._build_command(
        action=ActionType.WAIT, target=obs.position, intent_reason="wait_no_valid_move",
        is_escaping=False, algorithm="WAIT", nodes_expanded=0, subgoal="wait",
        info_loss=False, t0=__import__("time").perf_counter(), obs=obs,
    )
    assert cmd.action != ActionType.WAIT
    assert cmd.intent_reason == "anti_freeze_forced_move"
    assert brain._anti_freeze_triggered is True



def test_gamble_burst_ignores_unrelated_map_discovery_until_three_moves():
    brain = NPCBrain(ticks_per_game_day=86400, seed=23)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=2, y=1, tile_type=TileType.EMPTY.value)]
    )
    brain._active_goal = type("Goal", (), {
        "kind": "frontier", "cell": (2, 1), "priority": 1, "set_at_step": 1
    })()
    brain._active_destination = (2, 1)
    brain._active_subgoal = "frontier"
    brain._gamble_active = True
    brain._gamble_burst_remaining = 2
    brain._last_viability_check_step = 3

    def unexpected_reselection(_obs):
        raise AssertionError("ordinary map discovery must not break the GAMBLE burst")

    brain._rvk_select_subgoal = unexpected_reselection
    kind, target = brain._update_active_goal(
        _observation(step=4, position=(1, 1), energy=10.0),
        {"existing_map_changes": 1},
    )
    assert (kind, target) == ("frontier", (2, 1))
    assert brain._gamble_active is True
    assert brain._gamble_burst_remaining == 2



def test_survival_bet_activates_below_30_even_when_frontier_fits_soft_reserve():
    brain = NPCBrain(ticks_per_game_day=86400, seed=24)
    kind, target = brain._rvk_select_subgoal(
        _observation(step=1, position=(1, 1), energy=29.0)
    )
    assert kind == "frontier"
    assert target is not None
    assert brain._gamble_active is True
    assert brain._resource_strategy == "GAMBLE"
    assert brain._resource_reserve == 1.0



def test_gamble_frontier_arrival_does_not_restart_remaining_burst():
    brain = NPCBrain(ticks_per_game_day=86400, seed=25)
    brain.beliefs.update_from_observation(
        1, [CellPerception(x=2, y=1, tile_type=TileType.EMPTY.value)]
    )
    brain._active_goal = type("Goal", (), {
        "kind": "frontier", "cell": (2, 1), "priority": 1, "set_at_step": 1
    })()
    brain._active_destination = (2, 1)
    brain._active_subgoal = "frontier"
    brain._gamble_active = True
    brain._gamble_burst_remaining = 2
    brain._last_viability_check_step = 2

    kind, target = brain._update_active_goal(
        _observation(step=3, position=(2, 1), energy=9.0), {}
    )
    assert kind == "frontier"
    assert target is not None and target != (2, 1)
    assert brain._gamble_active is True
    assert brain._gamble_burst_remaining == 2
