from benchmarks.medical_research_evidence_live import CASES, MAP, make_record
from burhan_warrant.source_extractor import evaluate_claim_against_sealed_source

def test_fixture_cases_match_expected_warrant_verdicts():
    for case in CASES:
        result = evaluate_claim_against_sealed_source(
            make_record(case), request_id="TEST-" + case["case_id"],
            target_relation=case["target_relation"], target_scope=case["target_scope"])
        assert result["verdict"] == case["expected"], case["case_id"]
        assert result["validity_bounds"]["world_verified_promotion"] is False
        assert result["validity_bounds"]["conflicts_preserved"] is True

def test_verdict_label_mapping_is_complete():
    assert set(MAP) == {"JUSTIFIED", "INSUFFICIENT_WARRANT",
                        "UNDERDETERMINED", "CONDITIONALLY_JUSTIFIED"}
