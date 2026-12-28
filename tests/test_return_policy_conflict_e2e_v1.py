from benchmarks import return_policy_conflict_e2e_v1 as scenario


def test_return_policy_case_keeps_uncertainty_and_source_scope(monkeypatch):
    monkeypatch.setattr(
        scenario,
        "_gemini_extract",
        lambda model, timeout: {
            "prompt_messages": [],
            "raw_response": '{"rules":[],"unresolved_questions":[]}',
            "response_metadata": [],
            "model_output_trusted": False,
        },
    )

    report = scenario.run_suite("offline-test-model", 1.0)

    assert report["schema"] == "burhan.return-policy-conflict-e2e.v1"
    assert report["business_conclusions"]["return_eligibility_if_2024_memo_is_authoritative_and_applies_to_saudi"] == "NOT_ELIGIBLE_AFTER_40_DAYS"
    assert report["business_conclusions"]["saudi_applicability_from_supplied_summaries_alone"] == "UNDETERMINED"
    assert report["business_conclusions"]["full_refund_entitlement"] == "UNDETERMINED_NOT_STATED_IN_SUPPLIED_SUMMARIES"
    assert report["gemini_extraction"]["model_output_trusted"] is False
    assert report["source_treatment"]["unsigned_sales_email"].startswith("not admitted")
    assert report["source_treatment"]["UAE_branch_policy"].startswith("excluded")
    assert report["kernel_conditional_run"]["replay"]["integrity"] == "VALID"
    assert report["kernel_conditional_run"]["replay"]["gaps"] == "COMPLETE"
    assert report["kernel_conditional_run"]["replay"]["overall"] == "VERIFIED"
    assert report["report_sha256"]
