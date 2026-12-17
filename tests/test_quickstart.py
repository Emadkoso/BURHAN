"""Smoke tests for the dependency-free first-user quickstart."""

from sentience.quickstart import run_demo


def test_quickstart_runs_all_local_checks():
    result = run_demo()
    assert result.passed
    assert result.passed_checks == 3
    assert result.total_checks == 3
    assert result.checks == (
        "deception-feedback",
        "temporal-memory",
        "decision-audit",
    )
