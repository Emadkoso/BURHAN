from benchmarks.epistemic_audit_v2.runner import run


def test_epistemic_v2_runner_matches_frozen_oracle_after_reopen():
    report = run()
    assert report["case_count"] == 12
    for system in ("burhan_kae", "sqlite_epistemic"):
        for metric, result in report["summary"][system].items():
            assert result["successes"] == result["total"], (
                system, metric, result
            )
    for row in report["case_results"]:
        assert row["burhan_ledger_valid"] is True
        assert row["burhan_metrics"] == row["sqlite_metrics"]
