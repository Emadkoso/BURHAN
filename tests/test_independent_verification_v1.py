from benchmarks.independent_verification_v1 import run_conformance, run_suite


def test_independent_verification_fixtures_cover_fail_closed_and_conflict_states():
    report = run_conformance()

    assert report["scenario_count"] == 9
    assert report["passed"] == 9
    assert report["failed"] == 0
    assert all(row["pass"] for row in report["rows"])


def test_independent_verification_scalability_report_is_replayable():
    report = run_suite([5, 12])

    assert report["overall_pass"] is True
    assert report["design"]["network_calls"] == 0
    assert report["design"]["paid_api_calls"] == 0
    assert report["conformance"]["passed"] == 9
    assert [item["events"] for item in report["scalability"]] == [5, 12]
    assert all(item["restored_events"] == item["events"] for item in report["scalability"])
    assert all(item["ledger_valid"] for item in report["scalability"])
