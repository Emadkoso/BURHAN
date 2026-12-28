import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from burhan.agent_runtime import AgentRuntime, RuntimeConfigurationError
from burhan.evidence_bridge import EvidenceResolutionError, EvidenceVerificationBridge
from burhan.evidence_store import EvidenceStoreError, SQLiteEvidenceResolver, SQLiteEvidenceStore
from burhan_warrant.evidence_attestation import (
    HMACEvidenceRegistryVerifier, sign_evidence_registry_record,
)
from examples.python.evidence_decision_cycle import (
    _DEMO_ISSUER_ID, _DEMO_ONLY_KEY, _ebi_transition, _signed_warrant_request,
)


EVIDENCE_ID = "SQLITE-EVIDENCE-001"
PREMISE_ID = "P1"
SOURCE_ID = "host-source-001"
SPAN = "A host-ingested test observation with a signed expiry."


def make_record(*, expires_at=None, signature_key=_DEMO_ONLY_KEY):
    record = {
        "evidence_id": EVIDENCE_ID,
        "premise_id": PREMISE_ID,
        "source_id": SOURCE_ID,
        "evidence_span": SPAN,
        "verified": True,
        "source_authenticated": True,
        "content_verified": True,
        "scope": ["production"],
        "polarity": "support",
        "expires_at": expires_at or (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
    }
    return sign_evidence_registry_record(
        record, issuer_key_id=_DEMO_ISSUER_ID, signing_key=signature_key
    )


def make_resolver(store, *, expiry_override=None, ebi_refs=(EVIDENCE_ID,)):
    def warrant_factory(records, task, output):
        request = _signed_warrant_request()
        request["premises"] = [{
            "premise_id": records[0]["premise_id"],
            "source_id": records[0]["source_id"],
            "evidence_span": records[0]["evidence_span"],
            "verified": True,
            "supports_relation": "interventional",
            "scope": "production",
            "link_status": "explicit",
        }]
        request["decision"]["target_scope"] = "production"
        request["decision"]["target_relation"] = "interventional"
        return request

    def ebi_factory(records, task, output):
        transition = _ebi_transition()
        from dataclasses import replace
        input_claim = replace(transition.input_claims[0], evidence_refs=tuple(ebi_refs))
        output_claim = replace(transition.output_claim, evidence_refs=tuple(ebi_refs))
        return replace(transition, input_claims=(input_claim,), output_claim=output_claim)

    return SQLiteEvidenceResolver(
        store=store,
        warrant_request_factory=warrant_factory,
        ebi_transition_factory=ebi_factory,
        require_expiry=True,
    )


def make_bridge(store, *, ebi_refs=(EVIDENCE_ID,)):
    return EvidenceVerificationBridge(
        verifier=HMACEvidenceRegistryVerifier({_DEMO_ISSUER_ID: _DEMO_ONLY_KEY}),
        resolver=make_resolver(store, ebi_refs=ebi_refs),
    )


def put_one(store, **kwargs):
    store.register_signed_record(make_record(**kwargs))


def test_sqlite_registry_round_trip_and_audit(tmp_path):
    path = str(tmp_path / "evidence.sqlite3")
    store = SQLiteEvidenceStore(path)
    put_one(store)
    reopened = SQLiteEvidenceStore(path)
    loaded = reopened.get_many([EVIDENCE_ID])
    assert loaded[0]["evidence_id"] == EVIDENCE_ID
    assert reopened.audit()["integrity_valid"] is True
    assert reopened.audit()["record_count"] == 1


def test_duplicate_ids_cannot_overwrite_signed_records(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store)
    with pytest.raises(EvidenceStoreError, match="immutable"):
        put_one(store)


def test_revocation_tombstone_blocks_retrieval_and_cannot_be_repeated(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store)
    store.revoke(EVIDENCE_ID, "issuer revocation")
    with pytest.raises(EvidenceStoreError, match="revoked"):
        store.get_many([EVIDENCE_ID])
    with pytest.raises(EvidenceStoreError, match="already revoked"):
        store.revoke(EVIDENCE_ID, "duplicate revocation")


def test_record_digest_tampering_is_detected(tmp_path):
    path = str(tmp_path / "evidence.sqlite3")
    store = SQLiteEvidenceStore(path)
    put_one(store)
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE evidence_records SET record_json=? WHERE evidence_id=?",
            ('{"evidence_id":"SQLITE-EVIDENCE-001"}', EVIDENCE_ID),
        )
    with pytest.raises(EvidenceStoreError, match="digest mismatch"):
        store.get_many([EVIDENCE_ID])
    assert store.audit()["integrity_valid"] is False


def test_native_gate_accepts_record_loaded_from_persistent_store(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store)
    result = make_bridge(store).verify_result(
        task={"task_id": "good", "title": "Good evidence task"},
        worker_output={"evidence_refs": [EVIDENCE_ID]},
        decision_id="good",
    )
    assert result["verified"] is True
    assert result["verified_evidence_ids"] == [EVIDENCE_ID]
    assert result["warrant_verdict"] == "JUSTIFIED"
    assert result["ebi_decision_verdict"] == "PERMITTED"
    assert result["udt_integrity"] == "VALID"
    assert result["udt_gaps"] == "COMPLETE"
    assert result["replay_status"] == "VERIFIED"


def test_invalid_hmac_is_blocked_by_native_gate(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store, signature_key="wrong-key")
    result = make_bridge(store).verify_result(
        task={"task_id": "forged", "title": "Forged"},
        worker_output={"evidence_refs": [EVIDENCE_ID]},
        decision_id="forged",
    )
    assert result["verified"] is False
    assert result["allowed"] is False
    assert "EVIDENCE_REGISTRY_ATTESTATION_FAILED" in result["reasons"]


def test_expired_signed_record_is_blocked_by_native_gate(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    expired = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat().replace("+00:00", "Z")
    put_one(store, expires_at=expired)
    result = make_bridge(store).verify_result(
        task={"task_id": "expired", "title": "Expired"},
        worker_output={"evidence_refs": [EVIDENCE_ID]},
        decision_id="expired",
    )
    assert result["verified"] is False
    assert result["allowed"] is False
    assert any("EVIDENCE_EXPIRED" in reason for reason in result["reasons"])


def test_worker_cannot_name_missing_or_extra_evidence(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store)
    with pytest.raises(EvidenceResolutionError, match="unknown evidence"):
        make_bridge(store).verify_result(
            task={"task_id": "missing"},
            worker_output={"evidence_refs": ["not-in-store"]},
            decision_id="missing",
        )


def test_ebi_factory_must_bind_exact_worker_evidence_refs(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store)
    with pytest.raises(EvidenceResolutionError, match="exactly match"):
        make_bridge(store, ebi_refs=("other-evidence",)).verify_result(
            task={"task_id": "wrong-ebi"},
            worker_output={"evidence_refs": [EVIDENCE_ID]},
            decision_id="wrong-ebi",
        )


def test_runtime_persists_verified_evidence_and_independent_review(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store)
    bridge = make_bridge(store)
    runtime = AgentRuntime(
        workers={"documentarian": lambda task: {
            "summary": "Evidence-backed result",
            "evidence_refs": [EVIDENCE_ID],
            "changed_paths": [],
            "test_status": "not_run",
        }},
        journal_path=str(tmp_path / "runtime.sqlite3"),
        evidence_bridge=bridge,
    )
    runtime.create_task("runtime-good", "Evidence-backed task", ["documentation"])
    result = runtime.run_task("runtime-good")
    assert result["status"] == "review_required"
    assert result["result"]["evidence_verification"]["verified"] is True
    restarted = AgentRuntime(
        workers={"documentarian": lambda task: {
            "summary": "Evidence-backed result", "evidence_refs": [EVIDENCE_ID],
        }},
        journal_path=str(tmp_path / "runtime.sqlite3"),
        evidence_bridge=bridge,
    )
    restored = restarted.governance.tasks["runtime-good"]
    assert restored["result"]["evidence_verification"]["verified"] is True
    accepted = restarted.review_task(
        "runtime-good", "independent_reviewer-001", "accept",
        ["native evidence report verified", "independent result review completed"],
    )
    assert accepted["status"] == "accepted"
    assert restarted.audit()["integrity_valid"] is True


def test_runtime_requeues_and_audits_rejected_evidence(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store, signature_key="attacker-key")
    runtime = AgentRuntime(
        workers={"documentarian": lambda task: {
            "summary": "Untrusted result", "evidence_refs": [EVIDENCE_ID],
        }},
        journal_path=str(tmp_path / "runtime.sqlite3"),
        evidence_bridge=make_bridge(store),
    )
    runtime.create_task("runtime-bad", "Rejected evidence", ["documentation"])
    with pytest.raises(RuntimeConfigurationError, match="did not pass"):
        runtime.run_task("runtime-bad")
    assert runtime.governance.tasks["runtime-bad"]["status"] == "queued"
    event_types = [event["event_type"] for event in runtime.journal.events()]
    assert "worker_evidence_rejected" in event_types
    assert event_types[-1] == "worker_failed"


def test_runtime_requeues_revoked_or_missing_evidence(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store)
    store.revoke(EVIDENCE_ID, "withdrawn")
    runtime = AgentRuntime(
        workers={"documentarian": lambda task: {
            "summary": "Revoked evidence", "evidence_refs": [EVIDENCE_ID],
        }},
        journal_path=str(tmp_path / "runtime.sqlite3"),
        evidence_bridge=make_bridge(store),
    )
    runtime.create_task("runtime-revoked", "Revoked evidence", ["documentation"])
    with pytest.raises(RuntimeConfigurationError, match="could not be resolved"):
        runtime.run_task("runtime-revoked")
    assert runtime.governance.tasks["runtime-revoked"]["status"] == "queued"
    event_types = [event["event_type"] for event in runtime.journal.events()]
    assert "worker_evidence_resolution_failed" in event_types
    assert event_types[-1] == "worker_failed"


def test_verified_parallel_results_still_trigger_governance_path_conflict(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    put_one(store)
    runtime = AgentRuntime(
        workers={"documentarian": lambda task: {
            "summary": "Evidence-backed overlapping change",
            "evidence_refs": [EVIDENCE_ID],
            "changed_paths": ["shared/config.json"],
            "test_status": "passed",
        }},
        journal_path=str(tmp_path / "runtime.sqlite3"),
        evidence_bridge=make_bridge(store),
        max_workers=2,
    )
    runtime.create_task("overlap-a", "First overlapping change", ["documentation"])
    runtime.create_task("overlap-b", "Second overlapping change", ["documentation"])
    completed = runtime.run_many(["overlap-a", "overlap-b"])
    assert len(completed) == 2
    assert runtime.governance.tasks["overlap-a"]["status"] == "conflict"
    assert runtime.governance.tasks["overlap-b"]["status"] == "conflict"
    assert all(
        task["result"]["evidence_verification"]["verified"] is True
        for task in runtime.governance.tasks.values()
        if task["task_id"] in {"overlap-a", "overlap-b"}
    )
