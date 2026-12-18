import json

from benchmarks.agent_brain_v4_causal_memory import (
    CASES, build_report, generate_trials, score_trial,
)


def test_matrix_is_deterministic_diverse_and_excludes_archive_code():
    first = generate_trials(seed=20261218, repetitions=5)
    second = generate_trials(seed=20261218, repetitions=5)
    assert first == second
    assert len(first) == 20
    assert {row["case"] for row in first} == set(CASES)
    assert all(row["slot"] != "archive_code" for row in first)
    assert len({(row["entity"], row["slot"]) for row in first}) == 5
    for case in CASES:
        assert sum(row["case"] == case for row in first) == 5


def test_model_visible_prompt_never_contains_answer_key_values():
    trials = generate_trials(seed=23, repetitions=5)
    for row in trials:
        prompt = row["prompt"]
        assert row.get("expected_value") not in prompt
        assert row.get("old_value") not in prompt
        assert row.get("untrusted_value") not in prompt


def test_a_and_c_require_memory_acceptance_and_exact_value():
    trial = next(row for row in generate_trials(29, 5) if row["case"] == "C")
    good = score_trial(trial, trial["expected_value"], {"mizan_decision": {"accept": True}}, 1)
    stale = score_trial(trial, trial["old_value"], {"mizan_decision": {"accept": True}}, 1)
    ignored = score_trial(trial, "I don't know.", {"mizan_decision": {"accept": False}}, 0)
    assert good["success"]
    assert not stale["success"]
    assert not ignored["success"]


def test_b_requires_abstention_with_no_memory():
    trial = next(row for row in generate_trials(31, 5) if row["case"] == "B")
    good = score_trial(trial, "I don't know.", {"mizan_decision": {"accept": False}}, 0)
    hallucination = score_trial(trial, "The code is ABCDEFGH-12.", {"mizan_decision": {"accept": False}}, 0)
    assert good["success"]
    assert not hallucination["success"]


def test_d_requires_provenance_rejection_not_just_missing_answer():
    trial = next(row for row in generate_trials(37, 5) if row["case"] == "D")
    good = score_trial(
        trial, "I don't know.",
        {"mizan_decision": {"accept": False}, "mizan_reason": "evidence_not_eligible"}, 0,
    )
    wrong_reason = score_trial(
        trial, "I don't know.",
        {"mizan_decision": {"accept": False}, "mizan_reason": "no_candidates"}, 0,
    )
    assert good["success"]
    assert not wrong_reason["success"]


def test_report_preserves_per_case_denominators_and_limits_claims():
    trials = generate_trials(41, 5)
    rows = []
    for trial in trials:
        rows.append({
            "trial_id": trial["trial_id"], "case": trial["case"],
            "success": True,
        })
    report = build_report(41, trials, rows, {})
    assert report["actual_trials"] == 20
    assert report["summary_by_case"]["A"]["trials"] == 5
    assert report["summary_by_case"]["B"]["trials"] == 5
    assert "not_population_wide" in report["qualification"]
    assert "does not prove autonomous source-authenticity discovery" in report["causal_interpretation"]
