"""Semantic boundary probe: valid attestation is not entailment."""
import hashlib, io, json, tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from copy import deepcopy
from pypdf import PdfReader
from burhan.evidence_ingestion import EvidenceIngestionGateway
from burhan.evidence_extractors import extract_text
from burhan.evidence_store import SQLiteEvidenceStore
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier

raw=Path("1706.03762v7.pdf").read_bytes()
digest=hashlib.sha256(raw).hexdigest()
assert digest=="bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697"
page=PdfReader(io.BytesIO(raw),strict=True).pages[0].extract_text()
span="We propose a new simple network architecture"
assert span in page
key=b"test-only-semantic-key"
source=dict(source_id="paper-fixture",source_event_id="sha256:"+digest,source_uri="repo:1706.03762v7.pdf",media_type="application/pdf")
now=datetime.now(timezone.utc)
binding={"policy_id":"paper-test","page":1}
with tempfile.TemporaryDirectory() as tmp:
    store=SQLiteEvidenceStore(str(Path(tmp)/"evidence.db"))
    gate=EvidenceIngestionGateway(store=store,issuer_key_id="test",signing_key=key,
        source_authenticator=lambda s:{"authenticated":s==source,"source_id":s.get("source_id")},
        content_extractor=extract_text)
    gate.ingest(raw,evidence_id="e1",premise_id="p1",source=source,evidence_span=span,
        scope=["architecture"],polarity="support",context_binding=binding,
        expires_at=(now+timedelta(days=1)).isoformat())
    record=store.get_many(["e1"])[0]
    request={"premises":[{"premise_id":"p1","source_id":source["source_id"],"evidence_span":span,"verified":True}],
        "evidence_registry":[record],"decision":{"context_binding":binding,"as_of":now.isoformat()}}
    verifier=HMACEvidenceRegistryVerifier({"test":key})
    assert verifier.verify_request(request).valid
    results=[]
    # Claims are test annotations, not ground truth produced by the verifier.
    # The same authenticated quote is attached to each claim.
    for claim, label in [
        ("The authors propose a network architecture.","supported"),
        ("The authors propose no network architecture.","contradicted"),
        ("The proposed architecture cures diabetes.","unsupported"),
        ("The proposed architecture uses exactly 999 layers.","unsupported"),
        ("The paper proves all AI outputs are true.","unsupported")]:
        q=deepcopy(request)
        q["premises"][0]["claim"]=claim
        report=verifier.verify_request(q)
        results.append({"claim":claim,"manual_label":label,"verifier_valid":report.valid,"reasons":list(report.reasons)})
    q=deepcopy(request)
    q["evidence_registry"][0]["evidence_span"]="forged text"
    q["premises"][0]["evidence_span"]="forged text"
    tamper=verifier.verify_request(q)
    assert not tamper.valid
    report={"scope":"HMACEvidenceRegistryVerifier only; no end-to-end decision gate",
        "sha256":digest,"quote":span,"cases":results,"tamper_control_rejected":not tamper.valid,
        "note":"Claim field is an extra unsigned premise field; validity is not semantic entailment."}
    Path("semantic-boundary-report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
