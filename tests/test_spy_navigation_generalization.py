from benchmarks.spy_navigation_generalization import run


def test_generalization_suite_is_deterministic_and_covers_both_scenarios():
    first = run(seeds=20)
    second = run(seeds=20)
    assert first == second
    assert first["benchmark"] == "spy_navigation_generalization"
    assert first["seeds"] == 20
    assert first["marked_8_route_70pct_truth"]["sentience"]["trials"] == 20
    assert first["marked_8_route_70pct_truth"]["smart_astar"]["trials"] == 20
    assert first["unmarked_8_route"]["sentience"]["trials"] == 20
    assert first["unmarked_8_route"]["astar_belief_only"]["trials"] == 20
