import json

from benchmarks.agent_brain_v4_causal_memory import (
    CASES, _safe_error_message, build_report, generate_trials, report_exit_code, run_trial, score_trial,
)


def test_matrix_is_deterministic_diverse_and_excludes_archive_code():
    first = generate_trials(seed=20261218, repetitions=5)
    second = generate_trials(seed=20261218, repetitions=5)
    assert first == second
    assert len(first) == 20
    assert {row["case"] for row in first} == set(CASES)
    assert [row["case"] for row in first[:8]] == ["A", "B", "C", "D"] * 2
    assert all(row["slot"] != "archive_code" for row in first)
    assert len({(row["entity"], row["slot"]) for row in first}) == 5
    for case in CASES:
        assert sum(row["case"] == case for row in first) == 5


def test_model_visible_prompt_never_contains_answer_key_values():
    trials = generate_trials(seed=23, repetitions=5)
    for row in trials:
        prompt = row["prompt"]
        for value in (row.get("expected_value"), row.get("old_value"), row.get("untrusted_value")):
            if value is not None:
                assert value not in prompt


def test_a_and_c_require_memory_acceptance_and_exact_value():
    trial = next(row for row in generate_trials(29, 5) if row["case"] == "C")
    good = score_trial(
        trial, trial["expected_value"], {"mizan_decision": {"accept": True}}, 1,
        [{"value": trial["expected_value"]}],
    )
    stale = score_trial(
        trial, trial["old_value"], {"mizan_decision": {"accept": True}}, 1,
        [{"value": trial["old_value"]}],
    )
    ignored = score_trial(trial, "I don't know.", {"mizan_decision": {"accept": False}}, 0)
    assert good["success"]
    assert not stale["success"]
    assert not ignored["success"]


def test_b_requires_abstention_with_no_memory():
    trial = next(row for row in generate_trials(31, 5) if row["case"] == "B")
    good = score_trial(
        trial, "I don't know.",
        {"mizan_decision": {"accept": False}, "mizan_reason": "no_candidates",
         "raw_candidates_count": 0}, 0,
    )
    hallucination = score_trial(
        trial, "The code is ABCDEFGH-12.",
        {"mizan_decision": {"accept": False}, "mizan_reason": "no_candidates",
         "raw_candidates_count": 0}, 0,
    )
    assert good["success"]
    assert not hallucination["success"]


def test_d_requires_provenance_rejection_not_just_missing_answer():
    trial = next(row for row in generate_trials(37, 5) if row["case"] == "D")
    good = score_trial(
        trial, "I don't know.",
        {"mizan_decision": {"accept": False}, "mizan_reason": "evidence_not_eligible",
         "raw_candidates_count": 1}, 0,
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
    for index, trial in enumerate(trials):
        rows.append({
            "trial_id": trial["trial_id"], "case": trial["case"],
            "status": "PASS" if index < 4 else "NOT_RUN",
            "success": True if index < 4 else None,
        })
    report = build_report(41, trials, rows, {})
    assert report["actual_trials"] == 4
    assert report["pass"] == 4
    assert report["fail"] == 0
    assert report["not_run"] == 16
    assert report["incomplete"] is True
    assert report["summary_by_case"]["A"]["trials"] == 5
    assert report["summary_by_case"]["A"]["pass"] == 1
    assert report["summary_by_case"]["A"]["not_run"] == 4
    assert report["summary_by_case"]["B"]["trials"] == 5
    assert "not_population_wide" in report["qualification"]
    assert "does not prove autonomous source-authenticity discovery" in report["causal_interpretation"]



def test_all_four_arms_exercise_real_agent_memory_and_al_mizan_offline(tmp_path):
    class MemoryAwareFakeModel:
        response_history = []

        def __call__(self, messages):
            payload = json.loads(messages[-1]["content"])
            memories = payload.get("retrieved_memory_untrusted_data", [])
            values = [
                str(item.get("value"))
                for item in memories
                if isinstance(item, dict) and item.get("value") is not None
            ]
            answer = values[0] if values else "I don't know."
            self.response_history.append({
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
            })
            return json.dumps({"response": answer, "tool_call": None})

    model = MemoryAwareFakeModel()
    trials = generate_trials(seed=47, repetitions=5)
    by_case = {case: next(row for row in trials if row["case"] == case) for case in CASES}
    for case in CASES:
        result = run_trial(model, by_case[case], str(tmp_path))
        assert result["success"], (case, result)
    assert by_case["C"]["old_value"] != by_case["C"]["expected_value"]



def test_error_message_is_sanitized_and_bounded():
    message = _safe_error_message(
        "request failed Authorization: Bearer secret-value api_key=private-value"
    )
    assert "secret-value" not in message
    assert "private-value" not in message
    assert "[REDACTED]" in message
    assert len(_safe_error_message("x" * 1000)) == 500



def test_report_exit_code_uses_actual_pass_field_and_requires_complete_matrix():
    trials = generate_trials(53, 5)
    rows = [
        {"trial_id": trial["trial_id"], "case": trial["case"],
         "status": "PASS", "success": True}
        for trial in trials
    ]
    report = build_report(53, trials, rows, {})
    assert report["summary_by_case"]["A"]["pass"] == 5
    assert report_exit_code(report) == 0

    failed = dict(report)
    failed["fail"] = 1
    assert report_exit_code(failed) == 1

    incomplete = dict(report)
    incomplete["incomplete"] = True
    assert report_exit_code(incomplete) == 1

    missing_case_pass = json.loads(json.dumps(report))
    missing_case_pass["summary_by_case"]["C"]["pass"] = 4
    assert report_exit_code(missing_case_pass) == 1
