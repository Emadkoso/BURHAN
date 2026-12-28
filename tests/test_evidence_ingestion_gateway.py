from datetime import datetime, timedelta, timezone

import pytest

from burhan.evidence_ingestion import EvidenceIngestionError, EvidenceIngestionGateway
from burhan.evidence_store import EvidenceStoreError, SQLiteEvidenceStore
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier


ISSUER = "ingest-test-issuer"
KEY = b"local-test-key-never-for-production"
SOURCE = {
    "source_id": "source-42",
    "source_event_id": "event-unique-42",
    "source_uri": "https://publisher.example/doc/42",
    "media_type": "text/plain",
}
RAW = b"Official source excerpt: approved policy is 14 days."


def make_gateway(store, *, authenticated=True, max_bytes=4096):
    def authenticate(source):
        return {"authenticated": authenticated, "source_id": source["source_id"]}

    def extract(raw, media_type):
        assert media_type == "text/plain"
        return raw.decode("utf-8")

    return EvidenceIngestionGateway(
        store=store,
        issuer_key_id=ISSUER,
        signing_key=KEY,
        source_authenticator=authenticate,
        content_extractor=extract,
        max_bytes=max_bytes,
    )


def ingest(gateway, *, evidence_id="evidence-42", source=SOURCE, span="approved policy is 14 days.", expires_at=None):
    expiry = expires_at or (
        datetime.now(timezone.utc) + timedelta(days=1)
    ).isoformat().replace("+00:00", "Z")
    return gateway.ingest(
        RAW,
        evidence_id=evidence_id,
        premise_id="premise-42",
        source=source,
        evidence_span=span,
        scope=["returns"],
        polarity="support",
        expires_at=expiry,
        context_binding={"policy_id": "returns-v1"},
    )


def test_gateway_authenticates_extracts_signs_and_persists(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    result = ingest(make_gateway(store))
    record = store.get_many(["evidence-42"])[0]

    assert result["persisted"] is True
    assert result["signed"] is True
    assert record["content_sha256"] == __import__("hashlib").sha256(RAW).hexdigest()
    assert record["source_authenticated"] is True
    assert record["content_verified"] is True
    assert record["source_event_id"] == SOURCE["source_event_id"]
    audit = store.audit()
    assert audit["ingestion_event_count"] == 1
    assert audit["replay_index_mismatches"] == []
    assert audit["integrity_valid"] is True

    request = {
        "premises": [{
            "premise_id": record["premise_id"],
            "source_id": record["source_id"],
            "evidence_span": record["evidence_span"],
            "verified": True,
        }],
        "evidence_registry": [record],
        "decision": {"context_binding": {"policy_id": "returns-v1"}},
    }
    report = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request(request)
    assert report.valid is True
    assert report.verified_evidence_ids == ("evidence-42",)


def test_source_event_replay_is_rejected_even_with_a_new_evidence_id(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    gateway = make_gateway(store)
    ingest(gateway)
    with pytest.raises(EvidenceStoreError, match="source_event_id"):
        ingest(gateway, evidence_id="evidence-43")
    assert store.audit()["record_count"] == 1


def test_untrusted_or_mismatched_source_is_rejected_before_persistence(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    with pytest.raises(EvidenceIngestionError, match="not authenticated"):
        ingest(make_gateway(store, authenticated=False))
    assert store.audit()["record_count"] == 0


def test_authenticated_source_id_must_match_descriptor(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))

    def authenticate(source):
        return {"authenticated": True, "source_id": "different-source"}

    gateway = EvidenceIngestionGateway(
        store=store, issuer_key_id=ISSUER, signing_key=KEY,
        source_authenticator=authenticate,
        content_extractor=lambda raw, media_type: raw.decode("utf-8"),
    )
    with pytest.raises(EvidenceIngestionError, match="does not match"):
        ingest(gateway)
    assert store.audit()["record_count"] == 0


def test_excerpt_must_be_present_in_extracted_source(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    with pytest.raises(EvidenceIngestionError, match="not present"):
        ingest(make_gateway(store), span="invented policy statement")
    assert store.audit()["record_count"] == 0


def test_content_hash_and_provenance_are_covered_by_signature(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    ingest(make_gateway(store))
    record = dict(store.get_many(["evidence-42"])[0])
    record["content_sha256"] = "0" * 64
    request = {
        "premises": [{
            "premise_id": record["premise_id"],
            "source_id": record["source_id"],
            "evidence_span": record["evidence_span"],
            "verified": True,
        }],
        "evidence_registry": [record],
        "decision": {"context_binding": {"policy_id": "returns-v1"}},
    }
    report = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request(request)
    assert report.valid is False
    assert any("SIGNATURE_INVALID" in reason for reason in report.reasons)


def test_expired_timestamp_and_naive_timestamp_are_rejected(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    gateway = make_gateway(store)
    expired = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
    with pytest.raises(EvidenceIngestionError, match="later than"):
        ingest(gateway, expires_at=expired)
    with pytest.raises(EvidenceIngestionError, match="include a timezone"):
        ingest(gateway, evidence_id="evidence-naive", expires_at="2030-01-01T00:00:00")


def test_payload_size_limit_is_enforced(tmp_path):
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.sqlite3"))
    gateway = make_gateway(store, max_bytes=8)
    with pytest.raises(EvidenceIngestionError, match="max_bytes"):
        ingest(gateway)
    assert store.audit()["record_count"] == 0



def test_replay_index_tampering_is_reported_by_audit(tmp_path):
    import sqlite3

    path = str(tmp_path / "evidence.sqlite3")
    store = SQLiteEvidenceStore(path)
    ingest(make_gateway(store))
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE evidence_ingestion_events SET source_event_id=? WHERE evidence_id=?",
            ("altered-event-id", "evidence-42"),
        )
    audit = store.audit()
    assert audit["integrity_valid"] is False
    assert set(audit["replay_index_mismatches"]) == {
        SOURCE["source_event_id"], "altered-event-id"
    }
