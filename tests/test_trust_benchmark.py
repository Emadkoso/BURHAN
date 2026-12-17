from benchmarks.trust_benchmark import run


def test_trust_benchmark_is_paired_and_balanced():
    result = run(60)
    assert result["signs_per_seed"] == 6
    assert result["truth_balance_per_seed"] == {"true": 3, "false": 3}
    assert result["heldout_order_balance"] == {"honest_last": 30, "deceptive_last": 30}
    assert result["policies"]["evidence_filter"]["correct"] == 60
    assert result["policies"]["last_sign"]["correct"] == 30
    assert result["diagnostics"]["honest_source_selected"] == 60
    assert result["diagnostics"]["deceptive_source_rejected"] == 60
    assert result["paired_tests"]["evidence_filter_vs_last_sign"]["wins"] == 30
    assert result["paired_tests"]["evidence_filter_vs_last_sign"]["losses"] == 0
