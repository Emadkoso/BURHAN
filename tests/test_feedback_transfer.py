"""Regression coverage for verified feedback transfer through the production agent path."""

from benchmarks.agent_brain_feedback_transfer import (
    DeterministicTransferModel,
    run_agent_condition,
)


def test_verified_feedback_is_retrieved_after_restart_and_changes_transfer_action(tmp_path):
    result = run_agent_condition(
        DeterministicTransferModel(),
        "verified_feedback",
        "cooling-000",
        "cooling",
        str(tmp_path / "verified-feedback.json"),
    )

    assert result["feedback_added"] is True
    assert result["unverified_feedback_rejected"] is True
    assert result["memory_hits"] >= 1
    assert result["transfer_response"] == "inspect_coolant_level"
    assert result["success"] is True
