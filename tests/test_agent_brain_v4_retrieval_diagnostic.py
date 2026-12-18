import json

from benchmarks.agent_brain_v4_retrieval_diagnostic import diagnose_snapshot
from burhan.tii import TIIEngine


def test_diagnostic_reports_storage_and_candidate_gate_without_provider(tmp_path):
    snapshot = tmp_path / "agent-memory.json"
    memory = TIIEngine(ticks_per_game_day=86400)
    memory.observe(
        "archive-record",
        {"text": "Synthetic archive code 6BTGLS8E-05"},
        source="user_input",
        confidence=1.0,
    )
    memory.save(str(snapshot))

    report = diagnose_snapshot(
        str(snapshot),
        "What is the archive code?",
        recall_limit=5,
        expected_value="6BTGLS8E-05",
    )

    assert report["storage_exists"] is True
    assert report["expected_value_present_on_disk"] is True
    assert report["status"] == "diagnosed"
    assert report["candidate_scores_observed"] >= 1
    assert report["candidate_top_k"]
    candidate = report["candidate_top_k"][0]
    assert candidate["candidate_id"] == "archive-record"
    assert candidate["gate_decision"] == "ACCEPT"
    assert candidate["reason"] == "passed_retrieval_threshold"
    assert report["semantic_retrieval_active"] is False
    assert report["reranker_active"] is False


def test_diagnostic_reports_missing_snapshot_without_creating_it(tmp_path):
    snapshot = tmp_path / "missing.json"
    report = diagnose_snapshot(
        str(snapshot),
        "What is the archive code?",
        expected_value="6BTGLS8E-05",
    )

    assert report["storage_exists"] is False
    assert report["expected_value_present_on_disk"] is None
    assert report["status"] == "snapshot_missing"
    assert report["candidate_top_k"] == []
    assert not snapshot.exists()
