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
    assert result["drift"]["pattern"] == "6 verified true claims followed by 4 verified false claims"
    assert result["drift"]["below_default_selection_threshold"] is True
    assert len(result["drift"]["trust_after_each_false_claim"]) == 4
    assert result["drift"]["first_false_claim_below_threshold"] is not None
    assert result["unknown_source"]["below_default_selection_threshold"] is True
    # The current tracker leaves this 80%-accurate source barely above cutoff;
    # this records observed behavior, not a general noise-robustness guarantee.
    assert result["noise_20_percent"]["final_trust"] >= 0.45
