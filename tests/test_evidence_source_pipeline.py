from datetime import datetime, timedelta, timezone

import pytest

from burhan.evidence_ingestion import EvidenceIngestionGateway
from burhan.evidence_pipeline import EvidencePipelineError, EvidenceSourceIngestionPipeline
from burhan.evidence_sources import EvidenceSourcePayload
from burhan.evidence_store import SQLiteEvidenceStore
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier


ISSUER = "pipeline-test-issuer"
KEY = b"pipeline-test-key"
RAW = b'{"policy":"refund","status":"active"}'
SOURCE = {
    "source_id": "publisher-api",
    "source_event_id": "sha256:pipeline-event-1",
    "source_uri": "https://api.publisher.example/v1/policy",
    "media_type": "application/json",
}


class FakeConnector:
    def __init__(self, payload=None, error=None):
        self.payload = payload or EvidenceSourcePayload(RAW, SOURCE)
        self.error = error
        self.calls = []

    def fetch(self, url):
        self.calls.append(url)
        if self.error:
            raise self.error
        return self.payload


def make_pipeline(tmp_path, connector):
    store = SQLiteEvidenceStore(str(tmp_path / "pipeline.sqlite3"))

    def authenticate(source):
        return {
            "authenticated": source.get("source_id") == "publisher-api",
            "source_id": source.get("source_id"),
        }

    gateway = EvidenceIngestionGateway(
        store=store,
        issuer_key_id=ISSUER,
        signing_key=KEY,
        source_authenticator=authenticate,
        content_extractor=lambda raw, media_type: raw.decode("utf-8"),
    )
    return EvidenceSourceIngestionPipeline(connector=connector, gateway=gateway), store


def test_pipeline_fetches_authenticates_signs_and_persists(tmp_path):
    connector = FakeConnector()
    pipeline, store = make_pipeline(tmp_path, connector)
    expiry = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    result = pipeline.ingest_url(
        "https://api.publisher.example/v1/policy?region=jo",
        evidence_id="pipeline-evidence-1",
        premise_id="pipeline-premise-1",
        evidence_span='"status":"active"',
        scope=["refund-policy"],
        polarity="support",
        expires_at=expiry,
        context_binding={"policy_id": "refund-v1"},
    )

    assert connector.calls == ["https://api.publisher.example/v1/policy?region=jo"]
    assert result["signed"] is True
    assert result["persisted"] is True
    assert result["source_uri"] == SOURCE["source_uri"]
    assert "raw_bytes" not in result
    record = store.get_many(["pipeline-evidence-1"])[0]
    report = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request({
        "premises": [{
            "premise_id": record["premise_id"],
            "source_id": record["source_id"],
            "evidence_span": record["evidence_span"],
            "verified": True,
        }],
        "evidence_registry": [record],
        "decision": {"context_binding": {"policy_id": "refund-v1"}},
    })
    assert report.valid is True
    assert store.audit()["integrity_valid"] is True


def test_fetch_failure_does_not_write_to_registry(tmp_path):
    connector = FakeConnector(error=RuntimeError("network unavailable"))
    pipeline, store = make_pipeline(tmp_path, connector)
    expiry = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    with pytest.raises(RuntimeError, match="network unavailable"):
        pipeline.ingest_url(
            "https://api.publisher.example/v1/policy",
            evidence_id="never-written",
            premise_id="never-written-premise",
            evidence_span='"status":"active"',
            scope=["refund-policy"],
            polarity="support",
            expires_at=expiry,
        )
    assert store.audit()["record_count"] == 0


def test_invalid_connector_payload_is_rejected_before_registry_write(tmp_path):
    connector = FakeConnector(payload={"raw_bytes": RAW, "source": SOURCE})
    pipeline, store = make_pipeline(tmp_path, connector)
    expiry = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    with pytest.raises(EvidencePipelineError, match="EvidenceSourcePayload"):
        pipeline.ingest_url(
            "https://api.publisher.example/v1/policy",
            evidence_id="invalid-payload",
            premise_id="invalid-payload-premise",
            evidence_span='"status":"active"',
            scope=["refund-policy"],
            polarity="support",
            expires_at=expiry,
        )
    assert store.audit()["record_count"] == 0


def test_source_authentication_failure_does_not_persist(tmp_path):
    connector = FakeConnector(payload=EvidenceSourcePayload(
        RAW,
        dict(SOURCE, source_id="untrusted-source"),
    ))
    pipeline, store = make_pipeline(tmp_path, connector)
    expiry = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    with pytest.raises(ValueError, match="not authenticated"):
        pipeline.ingest_url(
            "https://api.publisher.example/v1/policy",
            evidence_id="untrusted-evidence",
            premise_id="untrusted-premise",
            evidence_span='"status":"active"',
            scope=["refund-policy"],
            polarity="support",
            expires_at=expiry,
        )
    assert store.audit()["record_count"] == 0
