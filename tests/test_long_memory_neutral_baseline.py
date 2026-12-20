from benchmarks.long_memory_neutral_baseline import (
    CORRECTION,
    CONTRADICTION,
    DISTRACTOR_COUNT,
    INITIAL_FACT,
    run_benchmark,
)


def test_long_memory_contradiction_benchmark_is_deterministic_and_auditable():
    report = run_benchmark()

    assert report["design"]["distractor_count"] == DISTRACTOR_COUNT == 40
    assert report["design"]["same_user_statements"] is True
    assert report["design"]["model_calls"] == 0

    burhan = report["conditions"]["burhan_tii"]
    assert burhan["conflicting_assertion_status"] == "conflict_unconfirmed"
    assert burhan["correct_after_conflict"] is True
    assert burhan["correct_after_explicit_correction"] is True
    assert burhan["history_preserved"] is True
    assert burhan["success"] is True

    baseline = report["conditions"]["neutral_text"]
    assert baseline["correct_latest_value"] is True
    assert baseline["history_retained_in_transcript"] is True
    assert baseline["success"] is True
    assert INITIAL_FACT
    assert CONTRADICTION
    assert CORRECTION


def test_report_does_not_claim_general_model_superiority():
    report = run_benchmark()
    assert "does not measure model reasoning" in report["interpretation"]
