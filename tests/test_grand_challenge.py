from benchmarks.grand_challenge import overall_status


def test_local_pass_does_not_claim_independent_challenge_completion():
    tracks = [
        {"track": "npc_decision", "status": "PASS"},
        {"track": "agent_brain_runtime", "status": "PASS"},
    ]
    assert overall_status(tracks) == "INCOMPLETE_EXTERNAL_BLIND_REPLICATION_REQUIRED"


def test_any_failed_or_missing_local_track_fails_closed():
    assert overall_status([]) == "LOCAL_TRACKS_FAILED_OR_INCOMPLETE"
    assert overall_status([{"track": "truth", "status": "FAIL"}]) == (
        "LOCAL_TRACKS_FAILED_OR_INCOMPLETE"
    )
    assert overall_status([{"track": "truth", "status": "NOT_RUN"}]) == (
        "LOCAL_TRACKS_FAILED_OR_INCOMPLETE"
    )
