"""One-off offline evaluation on a real repository document, not a truth verdict."""
import hashlib, json, tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from burhan.evidence_ingestion import EvidenceIngestionGateway
from burhan.evidence_extractors import extract_text
from burhan.evidence_store import SQLiteEvidenceStore
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier

path = "docs/DOCUMENT_SOURCE_SECURITY.md"
raw = Path(path).read_bytes()
digest = hashlib.sha256(raw).hexdigest()
span = "The connector does not implement DNS pinning."
assert span in raw.decode("utf-8")
source = {"source_id":"burhan-repository", "source_event_id":"sha256:"+digest,
          "source_uri":"repo:"+path, "media_type":"text/markdown"}
key = b"offline-test-only-issuer-key-32-bytes"
with tempfile.TemporaryDirectory() as tmp:
    store = SQLiteEvidenceStore(str(Path(tmp)/"evidence.sqlite3"))
    def authenticate(s):
        return {"authenticated": s == source, "source_id":s.get("source_id")}
    gateway = EvidenceIngestionGateway(store=store, issuer_key_id="offline-test",
        signing_key=key, source_authenticator=authenticate, content_extractor=extract_text)
    kwargs = dict(evidence_id="doc-e1", premise_id="doc-p1", source=source,
        evidence_span=span, scope=["connector-security"], polarity="support",
        expires_at=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
        context_binding={"policy_id":"offline-document-test"})
    result = gateway.ingest(raw, **kwargs)
    record = store.get_many(["doc-e1"])[0]
    request = {"premises":[{"premise_id":record["premise_id"],"source_id":record["source_id"],
        "evidence_span":record["evidence_span"],"verified":True}],
        "evidence_registry":[record],"decision":{"context_binding":{"policy_id":"offline-document-test"}}}
    verifier = HMACEvidenceRegistryVerifier({"offline-test":key})
    valid = verifier.verify_request(request).valid
    assert valid
    failures = {}
    for name, overrides in [
        ("missing_span", {"evidence_id":"doc-e2","premise_id":"doc-p2","evidence_span":"NONEXISTENT CLAIM"}),
        ("untrusted_source", {"evidence_id":"doc-e3","premise_id":"doc-p3","source":dict(source,source_id="other")}),
        ("replay", {})]:
        try:
            gateway.ingest(raw, **dict(kwargs, **overrides))
            failures[name] = False
        except (ValueError, RuntimeError):
            failures[name] = True
    assert all(failures.values()), failures
    assert store.audit()["integrity_valid"]
    report = {"document":path,"sha256":digest,"span":span,"signed":result["signed"],
        "persisted":result["persisted"],"signature_valid":valid,"negative_controls":failures,
        "registry_audit":store.audit(),"scope":"offline repository document; not external truth verification"}
    Path("real-document-report.json").write_text(json.dumps(report,indent=2,default=str))
    print(json.dumps(report,indent=2,default=str))
