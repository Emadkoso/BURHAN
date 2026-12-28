"""Page-grounded adversarial checks on the uploaded PDF (test keys only)."""
import hashlib, io, json, tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from copy import deepcopy
from pypdf import PdfReader
from burhan.evidence_ingestion import EvidenceIngestionGateway
from burhan.evidence_extractors import extract_text
from burhan.evidence_store import SQLiteEvidenceStore
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier

raw = Path("1706.03762v7.pdf").read_bytes()
assert hashlib.sha256(raw).hexdigest() == "bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697"
pages = [p.extract_text() or "" for p in PdfReader(io.BytesIO(raw), strict=True).pages]
# Select a real contiguous sentence fragment on the first page.
page = 1
span = "We propose a new simple network architecture"
assert span in pages[page-1], "expected first-page passage missing"
key = b"test-only-adversarial-key"
digest = hashlib.sha256(raw).hexdigest()
source = dict(source_id="paper-fixture", source_event_id="sha256:"+digest,
              source_uri="repo:1706.03762v7.pdf", media_type="application/pdf")
now = datetime.now(timezone.utc)
binding = {"policy_id":"paper-test", "page":page}
with tempfile.TemporaryDirectory() as tmp:
    store = SQLiteEvidenceStore(str(Path(tmp)/"evidence.db"))
    def auth(s):
        return {"authenticated":s == source, "source_id":s.get("source_id")}
    gate = EvidenceIngestionGateway(store=store, issuer_key_id="test", signing_key=key,
        source_authenticator=auth, content_extractor=extract_text)
    args = dict(evidence_id="e1", premise_id="p1", source=source, evidence_span=span,
                scope=["architecture"], polarity="support", context_binding=binding,
                expires_at=(now+timedelta(days=1)).isoformat())
    gate.ingest(raw, **args)
    record = store.get_many(["e1"])[0]
    request = {"premises":[{"premise_id":"p1","source_id":source["source_id"],
                           "evidence_span":span,"verified":True}],
               "evidence_registry":[record],
               "decision":{"context_binding":binding,"as_of":now.isoformat()}}
    verifier = HMACEvidenceRegistryVerifier({"test":key})
    assert verifier.verify_request(request).valid
    results = {}
    def check(name, req, expected):
        report = verifier.verify_request(req)
        results[name] = {"rejected":not report.valid,"reasons":list(report.reasons)}
        assert not report.valid and any(expected in x for x in report.reasons), (name, report)
    for field, value in [("evidence_span","forged claim"),("source_id","other"),
                         ("scope",["medical"]),("polarity","refute"),
                         ("content_sha256","0"*64),("context_binding",{"policy_id":"other","page":page})]:
        q=deepcopy(request)
        q["evidence_registry"][0][field]=value
        # Align premise/binding where necessary to test signature rather than mismatch.
        if field=="evidence_span": q["premises"][0][field]=value
        if field=="source_id": q["premises"][0][field]=value
        if field=="context_binding": q["decision"]["context_binding"]=value
        check("tamper_"+field,q,"SIGNATURE_INVALID")
    q=deepcopy(request); q["decision"]["context_binding"]["page"]=2
    check("wrong_page_binding",q,"CONTEXT_BINDING_MISMATCH")
    q=deepcopy(request); q["decision"]["as_of"]=(now+timedelta(days=2)).isoformat()
    check("expired",q,"EXPIRED")
    q=deepcopy(request); q["evidence_registry"].append(deepcopy(record))
    check("ambiguous",q,"MISSING_OR_AMBIGUOUS")
    q=deepcopy(request); q["evidence_registry"][0]["issuer_key_id"]="unknown"
    check("unknown_issuer",q,"UNTRUSTED_ISSUER")
    audit=store.audit()
    assert audit["integrity_valid"]
    report={"sha256":digest,"pages":len(pages),"page":page,"span":span,
            "valid_control":True,"attacks":results,"audit":audit,
            "limitations":["page binding is signed metadata; page membership checked by experiment, not gateway",
            "no semantic entailment, publisher authentication or independent checkpoint"]}
    Path("pdf-adversarial-report.json").write_text(json.dumps(report,indent=2,default=str))
    print(json.dumps(report,indent=2,default=str))
