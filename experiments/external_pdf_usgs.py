"""External PDF ingestion experiment; HTTPS transport is not proof of truth."""
import hashlib, json, tempfile, urllib.request
from pathlib import Path
from datetime import datetime, timedelta, timezone
from burhan.evidence_ingestion import EvidenceIngestionGateway
from burhan.evidence_extractors import extract_text
from burhan.evidence_store import SQLiteEvidenceStore
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier

URL = "https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("redirects forbidden")
opener = urllib.request.build_opener(NoRedirect())
with opener.open(URL, timeout=45) as response:
    assert response.status == 200 and response.geturl() == URL
    raw = response.read(10 * 1024 * 1024 + 1)
assert raw.startswith(b"%PDF-") and len(raw) <= 10 * 1024 * 1024
digest = hashlib.sha256(raw).hexdigest()
extracted = extract_text(raw, "application/pdf")
span = "Risk Management Framework"
assert span in extracted, "expected phrase not extracted"
source = dict(source_id="nist-pubs", source_event_id="sha256:"+digest,
              source_uri=URL, media_type="application/pdf")
key = b"test-only-external-pdf-issuer-key"
with tempfile.TemporaryDirectory() as tmp:
    store = SQLiteEvidenceStore(str(Path(tmp)/"evidence.sqlite3"))
    def authenticate(s):
        # Host fetched these bytes directly over HTTPS from the exact allowlisted URL.
        return {"authenticated": s == source, "source_id": s.get("source_id")}
    gateway = EvidenceIngestionGateway(store=store, issuer_key_id="pdf-test",
        signing_key=key, source_authenticator=authenticate, content_extractor=extract_text)
    args = dict(evidence_id="pdf-e1", premise_id="pdf-p1", source=source,
        evidence_span=span, scope=["water-quality-methods"], polarity="support",
        expires_at=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
        context_binding={"policy_id":"external-pdf-test"})
    result = gateway.ingest(raw, **args)
    record = store.get_many(["pdf-e1"])[0]
    request = {"premises":[{"premise_id":record["premise_id"],"source_id":record["source_id"],
        "evidence_span":record["evidence_span"],"verified":True}],
        "evidence_registry":[record],"decision":{"context_binding":{"policy_id":"external-pdf-test"}}}
    verifier = HMACEvidenceRegistryVerifier({"pdf-test":key})
    assert verifier.verify_request(request).valid
    rejected = {}
    for name, changes in [
        ("absent_span",dict(evidence_id="pdf-e2",premise_id="pdf-p2",evidence_span="NONEXISTENT_BURHAN_CLAIM")),
        ("untrusted_source",dict(evidence_id="pdf-e3",premise_id="pdf-p3",source=dict(source,source_id="other"))),
        ("replay",{})]:
        try:
            gateway.ingest(raw, **dict(args, **changes))
            rejected[name] = False
        except (ValueError, RuntimeError):
            rejected[name] = True
    assert all(rejected.values()), rejected
    audit = store.audit()
    assert audit["integrity_valid"]
    report = dict(url=URL, sha256=digest, bytes=len(raw), extracted_chars=len(extracted),
        span=span, signed=result["signed"], persisted=result["persisted"],
        signature_valid=True, rejected=rejected, audit=audit,
        limitations=["HTTPS host allowlist, not publisher digital signature",
                     "span presence is not semantic truth", "no independent checkpoint",
                     "no page-level provenance or OCR tested"])
    Path("external-pdf-report.json").write_text(json.dumps(report,indent=2,default=str))
    print(json.dumps(report,indent=2,default=str))
