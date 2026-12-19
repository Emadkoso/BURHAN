from benchmarks.cim_randomized_topology_stress import run_benchmark


def test_randomized_topology_stress_detects_reachable_nodes_and_rejects_no_path_controls():
    result = run_benchmark(graph_seeds=12, seed=20261219)
    cases = result["cases"]
    positive = cases["random_dag_cascade"]
    assert positive["episode_detection_rate"] > 0.80
    assert positive["candidate_node_precision"] == 1.0
    assert cases["two_independent_sources"]["candidate_node_precision"] == 1.0
    for name in (
        "reversed_dag_no_path",
        "source_out_edges_removed",
        "sink_local_disturbance",
    ):
        assert cases[name]["false_candidate_episode_rate"] == 0.0
        assert cases[name]["false_positive_nodes"] == 0
        assert cases[name]["candidate_node_precision"] is None
        assert cases[name]["candidate_node_recall"] is None


def test_randomized_topology_report_is_reproducible():
    assert run_benchmark(graph_seeds=5, seed=1234) == run_benchmark(graph_seeds=5, seed=1234)
