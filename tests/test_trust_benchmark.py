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



def test_source_ids_are_opaque_and_randomized_per_seed():
    result = run(60)
    examples = result["opaque_source_id_examples"]
    assert len(examples) == 2
    assert all(len(value) == 15 and value.startswith("source_") for value in examples)
    assert all(all(ch in "0123456789abcdef" for ch in value[7:]) for value in examples)
    assert result["source_id_scheme"] == "opaque_per_seed_hex_identifiers"
    assert result["policies"]["evidence_filter"]["correct"] == 60


def test_drift_noise_and_unknown_source_are_reported_separately():
    from benchmarks.trust_benchmark import run_stress_scenarios

    result = run_stress_scenarios()
    assert result["drift"]["below_default_selection_threshold"] is True
    assert result["unknown_source"]["below_default_selection_threshold"] is True
    # Current multiplicative contradiction penalty is intentionally exposed here:
    # the test records its behavior rather than claiming 20%-noise robustness.
    assert result["noise_20_percent"]["final_trust"] < 0.45
