import pytest

from benchmarks.independent_v1_1.runner import AXES, CASES_PER_AXIS, run_benchmark


@pytest.fixture(scope="module")
def report():
    return run_benchmark()


def test_all_security_axes_have_balanced_cases(report):
    assert report["case_count"] == CASES_PER_AXIS * len(AXES)
    assert report["axes"] == list(AXES)
    assert len(report["dataset_sha256"]) == 64
    assert len(report["report_sha256"]) == 64
    for axis in AXES:
        assert len(report["case_results"][axis]) == CASES_PER_AXIS


def test_burhan_and_sqlite_reference_pass_same_security_contract(report):
    for axis in AXES:
        assert report["summary"][axis]["burhan"]["successes"] == CASES_PER_AXIS
        assert report["summary"][axis]["sqlite_reference"]["successes"] == CASES_PER_AXIS


def test_sybil_cases_do_not_count_multiple_keys_as_independent(report):
    rows = report["case_results"]["issuer_independence"]
    same_issuer = [row for row in rows if row["same_issuer"]]
    distinct_issuers = [row for row in rows if not row["same_issuer"]]
    assert all(row["burhan"] for row in same_issuer + distinct_issuers)
    assert all(row["burhan_status"] == "UNKNOWN" for row in same_issuer)
    assert all(row["verified_signatures"] == 5 for row in rows)


def test_assumption_invalidation_cascades_only_through_dependent_lineage(report):
    assert all(row["burhan"] and row["sqlite_reference"]
               for row in report["case_results"]["assumption_invalidation"])


def test_policy_provider_is_fail_closed(report):
    assert all(row["burhan"] and row["sqlite_reference"]
               for row in report["case_results"]["disclosure_fail_closed"])


def test_report_discloses_limitations_and_no_external_calls(report):
    assert report["design"]["network_calls"] == 0
    assert report["design"]["model_calls"] == 0
    assert report["design"]["paid_api_calls"] == 0
    assert any("not an external held-out corpus" in item for item in report["limitations"])
