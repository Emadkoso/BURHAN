from benchmarks.cim_multinode_specificity import run_benchmark


def test_multinode_benchmark_detects_forward_chain_without_negative_candidates():
    result = run_benchmark(episodes_per_case=25, seed=20261219)
    assert result["cases"]["positive_chain"]["episode_detection_rate"] == 1.0
    assert result["cases"]["positive_chain"]["candidate_node_recall"] == 1.0
    for case in ("no_edge", "reversed_edge", "isolated_disturbance", "self_decay"):
        assert result["cases"][case]["false_candidate_episode_rate"] == 0.0
