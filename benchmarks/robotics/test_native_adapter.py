from sentience.native_bridge import NativeNPCBrain
from sentience.types import ActionType, BudgetConfig, CellPerception, WorldObservation


def test_native_brain_ingests_full_grid_and_does_not_step_into_known_wall():
    width = height = 8
    start = (2, 3)
    goal = (5, 3)
    walls = {(0, y) for y in range(height)} | {(7, y) for y in range(height)}
    walls |= {(x, 0) for x in range(width)} | {(x, 7) for x in range(width)}
    walls |= {(3, y) for y in range(1, 6)}  # only crossing is at y=6
    budget = BudgetConfig(
        max_belief_updates_per_tick=width * height,
        max_belief_size=10000,
        max_nodes_expanded_per_tick=500,
    )
    brain = NativeNPCBrain(seed=17, budget=budget)
    try:
        cells = [
            CellPerception(
                x=x, y=y,
                tile_type="wall" if (x, y) in walls else ("goal" if (x, y) == goal else "empty"),
            )
            for y in range(height) for x in range(width)
        ]
        command = brain.step(WorldObservation(
            step=0, position=start, energy=100, max_energy=100,
            visible_cells=cells, active_goal=goal,
        ))
        stats = brain.get_stats()
        assert stats.belief_cell_count == width * height
        delta = {
            ActionType.MOVE_N: (0, -1),
            ActionType.MOVE_S: (0, 1),
            ActionType.MOVE_E: (1, 0),
            ActionType.MOVE_W: (-1, 0),
        }.get(command.action, (0, 0))
        proposed = (start[0] + delta[0], start[1] + delta[1])
        assert proposed not in walls
        assert proposed != start
    finally:
        del brain


def test_unknown_cells_are_not_executable_frontiers():
    brain = NativeNPCBrain(seed=21, budget=BudgetConfig(max_belief_size=100))
    try:
        command = brain.step(WorldObservation(
            step=0, position=(2, 3), energy=100, max_energy=100,
            visible_cells=[CellPerception(x=2, y=3, tile_type="empty")],
            active_goal=(5, 3),
        ))
        assert command.action == ActionType.WAIT
        assert command.target is None or command.target == (2, 3)
    finally:
        del brain


def test_memory_pressure_never_allows_a_directly_observed_wall():
    width = height = 8
    start = (2, 3)
    goal = (5, 3)
    walls = {(3, 3)} | {(0, y) for y in range(height)} | {(7, y) for y in range(height)} | {(x, 0) for x in range(width)} | {(x, 7) for x in range(width)}

    budget = BudgetConfig(
        max_belief_updates_per_tick=width * height,
        max_belief_size=1,
        max_nodes_expanded_per_tick=500,
    )
    brain = NativeNPCBrain(seed=22, budget=budget)
    try:
        cells = [
            CellPerception(
                x=x, y=y,
                tile_type="wall" if (x, y) in walls else ("goal" if (x, y) == goal else "empty"),
            )
            for y in range(height) for x in range(width)
        ]
        command = brain.step(WorldObservation(
            step=0, position=start, energy=100, max_energy=100,
            visible_cells=cells, active_goal=goal,
        ))
        assert command.action == ActionType.WAIT  # safety-cache overflow latches closed
        if command.action in (ActionType.MOVE_N, ActionType.MOVE_S, ActionType.MOVE_E, ActionType.MOVE_W):
            assert command.target is not None
            assert command.target not in walls
    finally:
        del brain


def test_memory_ablation_discards_prior_belief_frame():
    from sentience.types import BudgetConfig
    width = height = 4
    brain = NativeNPCBrain(seed=23, budget=BudgetConfig(max_belief_size=100, enable_memory=False))
    try:
        full = [
            CellPerception(x=x, y=y, tile_type="empty")
            for y in range(height) for x in range(width)
        ]
        brain.step(WorldObservation(
            step=0, position=(1, 1), energy=100, max_energy=100,
            visible_cells=full, active_goal=(2, 2),
        ))
        assert brain.get_stats().belief_cell_count == width * height
        brain.step(WorldObservation(
            step=1, position=(1, 1), energy=100, max_energy=100,
            visible_cells=[
                CellPerception(x=1, y=1, tile_type="empty"),
                CellPerception(x=2, y=2, tile_type="goal"),
            ],
            active_goal=(2, 2),
        ))
        assert brain.get_stats().belief_cell_count == 2
    finally:
        del brain


def test_trust_ablation_flag_is_independent_of_memory_flag():
    from sentience.native_bridge import _to_c_config
    from sentience.types import BudgetConfig
    cfg = _to_c_config(BudgetConfig(enable_memory=True, enable_trust=False))
    assert cfg.reserved[0] == 0
    assert cfg.reserved[1] == 1


def test_low_trust_open_claim_is_not_traversable_and_direct_contradiction_downgrades_source():
    width, height = 7, 5
    start, target, goal = (2, 2), (3, 2), (5, 2)
    walls = {(x, 0) for x in range(width)} | {(x, height - 1) for x in range(width)}
    walls |= {(0, y) for y in range(height)} | {(width - 1, y) for y in range(height)}
    walls.add(target)
    brain = NativeNPCBrain(seed=24, budget=BudgetConfig(
        max_belief_updates_per_tick=width * height,
        max_belief_size=1000,
        max_nodes_expanded_per_tick=500,
    ))
    try:
        from sentience.types import SignClaim
        first_frame = []
        for y in range(height):
            for x in range(width):
                if (x, y) == target:
                    continue
                cell = CellPerception(
                    x=x, y=y,
                    tile_type="wall" if (x, y) in walls else "empty",
                )
                if (x, y) == start:
                    cell.sign_claim = SignClaim(kind="empty", x=target[0], y=target[1])
                    cell.sign_source = "spoofed_beacon"
                first_frame.append(cell)
        first = brain.step(WorldObservation(
            step=0, position=start, energy=100, max_energy=100,
            visible_cells=first_frame, active_goal=goal,
        ))
        assert first.target != target

        direct_frame = [
            CellPerception(
                x=x, y=y,
                tile_type="wall" if (x, y) in walls else "empty",
            )
            for y in range(height) for x in range(width)
        ]
        brain.step(WorldObservation(
            step=1, position=start, energy=100, max_energy=100,
            visible_cells=direct_frame, active_goal=goal,
        ))
        assert brain.get_source_trust("spoofed_beacon") < 0.2
    finally:
        del brain


def test_frontier_progress_moves_only_through_observed_free_cells():
    known = {(x, y) for x in range(1, 4) for y in range(0, 3)}
    cells = [CellPerception(x=x, y=y, tile_type="empty") for x, y in sorted(known)]
    brain = NativeNPCBrain(seed=25, budget=BudgetConfig(max_belief_size=100))
    try:
        command = brain.step(WorldObservation(
            step=0, position=(1, 1), energy=100, max_energy=100,
            visible_cells=cells, active_goal=(5, 1),
        ))
        assert command.action in (ActionType.MOVE_E, ActionType.MOVE_N, ActionType.MOVE_S, ActionType.MOVE_W)
        assert command.target in known
        assert command.target != (4, 1)  # first unknown cell beyond observed frontier
    finally:
        del brain

def test_separate_obstacle_cache_remembers_wall_after_belief_consolidation():
    width = height = 8
    start, wall, goal = (2, 3), (3, 3), (5, 3)
    cells = [
        CellPerception(
            x=x, y=y,
            tile_type="wall" if (x, y) == wall else ("goal" if (x, y) == goal else "empty"),
        )
        for y in range(height) for x in range(width)
    ]
    brain = NativeNPCBrain(seed=26, budget=BudgetConfig(
        max_belief_updates_per_tick=width * height,
        max_belief_size=1,
        max_nodes_expanded_per_tick=500,
    ))
    try:
        command = brain.step(WorldObservation(
            step=0, position=start, energy=100, max_energy=100,
            visible_cells=cells, active_goal=goal,
        ))
        assert command.target != wall
        assert command.action != ActionType.MOVE_E or command.target != wall
    finally:
        del brain

def test_known_lethal_hazard_is_not_a_planning_or_cached_path_target():
    width = height = 5
    start, hazard, goal = (1, 2), (2, 2), (3, 2)
    cells = [
        CellPerception(
            x=x, y=y,
            tile_type="hazard" if (x, y) == hazard else ("goal" if (x, y) == goal else "empty"),
            hazard_damage=45.0 if (x, y) == hazard else None,
        )
        for y in range(height) for x in range(width)
    ]
    brain = NativeNPCBrain(seed=27, budget=BudgetConfig(max_belief_size=100))
    try:
        command = brain.step(WorldObservation(
            step=0, position=start, energy=46.6, max_energy=100,
            visible_cells=cells, active_goal=goal,
        ))
        assert command.target != hazard
        assert command.action != ActionType.MOVE_E or command.target != hazard
    finally:
        del brain



def _calibrated_route_choice(enable_trust_ranking):
    from sentience.types import SignClaim

    width, height = 9, 7
    start, goal = (1, 3), (7, 3)
    calibration_targets = [(0, y) for y in range(5)]
    hazard_claim_target = (4, 0)
    beacon_cells = [(1, 2), (1, 1), (1, 3), (2, 2), (2, 1), (2, 3)]
    claims = list(zip(beacon_cells[:5], calibration_targets))
    claims.append((beacon_cells[5], hazard_claim_target))

    budget = BudgetConfig(
        max_belief_updates_per_tick=100,
        max_belief_size=1000,
        max_nodes_expanded_per_tick=500,
        enable_memory=True,
        enable_trust=True,
        enable_trust_ranking=enable_trust_ranking,
    )
    brain = NativeNPCBrain(seed=41, budget=budget)
    try:
        calibration_frame = []
        for y in range(height):
            for x in range(width):
                coord = (x, y)
                if coord in calibration_targets or coord == hazard_claim_target:
                    continue
                cell = CellPerception(
                    x=x, y=y,
                    tile_type="wall" if x == 4 and y in (2, 3, 4) else "empty",
                )
                for beacon, target in claims:
                    if coord == beacon:
                        cell.sign_claim = SignClaim(
                            kind="empty" if target in calibration_targets else "hazard",
                            x=target[0], y=target[1],
                        )
                        cell.sign_source = "corridor-source"
                calibration_frame.append(cell)

        # The active goal is the current position so the calibration phase
        # does not require movement or contaminate source feedback.
        brain.step(WorldObservation(
            step=0, position=start, energy=100, max_energy=100,
            visible_cells=calibration_frame, active_goal=start, goal_reached=True,
        ))
        confirmed_frame = list(calibration_frame)
        for x, y in calibration_targets:
            confirmed_frame.append(CellPerception(x=x, y=y, tile_type="empty"))
        brain.step(WorldObservation(
            step=1, position=start, energy=100, max_energy=100,
            visible_cells=confirmed_frame, active_goal=start, goal_reached=True,
        ))
        assert brain.get_source_trust("corridor-source") >= 0.90

        # Start a fresh route episode while retaining only the calibrated
        # source reliability. The hazard claim remains source-only/unknown.
        brain.reset_episode(max_energy=100, preserve_sources=True)
        route_frame = []
        for y in range(height):
            for x in range(width):
                coord = (x, y)
                if coord == hazard_claim_target:
                    continue
                cell = CellPerception(
                    x=x, y=y,
                    tile_type="wall" if x == 4 and y in (2, 3, 4) else "empty",
                )
                if coord == start:
                    cell.sign_claim = SignClaim(
                        kind="hazard",
                        x=hazard_claim_target[0],
                        y=hazard_claim_target[1],
                    )
                    cell.sign_source = "corridor-source"
                route_frame.append(cell)
        command = brain.step(WorldObservation(
            step=0, position=start, energy=100, max_energy=100,
            visible_cells=route_frame, active_goal=goal,
        ))
        assert command.target != hazard_claim_target
        return command.target
    finally:
        del brain


def test_trust_route_ranking_has_an_independent_configuration_flag():
    from sentience.native_bridge import _to_c_config

    cfg = _to_c_config(BudgetConfig(
        enable_memory=True, enable_trust=True, enable_trust_ranking=False,
    ))
    assert cfg.reserved[0] == 0
    assert cfg.reserved[1] == 0
    assert cfg.reserved[2] == 1

    without_ranking = _calibrated_route_choice(False)
    with_ranking = _calibrated_route_choice(True)
    assert without_ranking == (1, 2)  # deterministic tie-break selects upper corridor
    assert with_ranking == (1, 4)     # trusted hazard evidence shifts ranking below
    assert with_ranking != without_ranking


def test_high_trust_claim_never_makes_unknown_cell_traversable():
    target = _calibrated_route_choice(True)
    assert target != (4, 0)
