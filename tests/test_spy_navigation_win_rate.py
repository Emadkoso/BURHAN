from benchmarks.spy_navigation_win_rate import (
    _paired_sign_test,
    _wilson,
    run,
)


def test_paired_sign_test_counts_wins_losses_and_ties():
    result = _paired_sign_test(
        [True, True, False, False, True],
        [False, True, True, False, True],
    )
    assert result["candidate_wins"] == 1
    assert result["candidate_losses"] == 1
    assert result["ties"] == 3
    assert result["two_sided_exact_p"] == 1.0


def test_wilson_interval_contains_observed_rate():
    low, high = _wilson(7, 10)
    assert 0.0 <= low <= 0.7 <= high <= 1.0


def test_spy_navigation_benchmark_is_seeded_and_reports_both_baselines():
    first = run(seeds=20)
    second = run(seeds=20)
    assert first == second
    assert first["benchmark"] == "spy_navigation_win_rate"
    assert first["seeds"] == 20
    assert first["results"]["sentience"]["trials"] == 20
    assert first["results"]["blind_route_baseline"]["trials"] == 20
    assert first["results"]["latest_sign_baseline"]["trials"] == 20
    assert first["results"]["astar_belief_only_baseline"]["trials"] == 20
    assert first["results"]["smart_astar_sign_search_baseline"]["trials"] == 20
    assert set(first["paired_comparisons"]) == {
        "sentience_vs_blind_route",
        "sentience_vs_latest_sign",
        "sentience_vs_astar_belief_only",
        "sentience_vs_smart_astar_sign_search",
    }
    assert len(first["episodes"]) == 20
    assert all("source_roles" in episode for episode in first["episodes"])
    assert all("astar_belief_only" in episode for episode in first["episodes"])
    assert all("smart_astar_sign_search" in episode for episode in first["episodes"])
