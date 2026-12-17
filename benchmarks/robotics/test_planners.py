from benchmarks.robotics.planners import DStarLite, shortest_path


def test_astar_and_dijkstra_agree_on_unit_cost_grid():
    blocked = {(2, 1), (2, 2), (2, 3)}
    a = shortest_path((0, 0), (4, 4), blocked, 5, 5, True)
    d = shortest_path((0, 0), (4, 4), blocked, 5, 5, False)
    assert a is not None and d is not None
    assert len(a) == len(d)


def test_dstar_lite_matches_replanned_astar_after_edge_update():
    blocked = {(2, 1), (2, 2), (2, 3)}
    planner = DStarLite(5, 5, (0, 0), (4, 4), blocked)
    first = planner.next_step()
    assert first is not None
    planner.update_blocked((1, 0), True)
    path = shortest_path((0, 0), (4, 4), blocked | {(1, 0)}, 5, 5, True)
    assert path is not None
    assert planner.next_step() == path[1]
