from benchmarks.active_experiment_selection import run


def test_active_selection_beats_random_and_boundary_on_frozen_synthetic_cases():
    report = run(repetitions=200, noise_sigma=0.02, seed=20261219)

    assert report["active_beats_random"]
    assert report["active_beats_boundary"]
    assert len(report["cases"]) == 3
    for case in report["cases"]:
        assert 0.0 < case["active_candidate_x"] < 1.0
        assert case["accuracy"]["active"] > case["accuracy"]["boundary"]
