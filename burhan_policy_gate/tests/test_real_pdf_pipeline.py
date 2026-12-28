"""Real PDF ingestion integration; policy case is a synthetic harness, not a truth oracle."""
import hashlib
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from burhan.evidence_extractors import extract_text
from burhan.evidence_ingestion import EvidenceIngestionGateway, EvidenceIngestionError
from burhan.evidence_store import SQLiteEvidenceStore
from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel, Polarity
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from policy_gate.cognitive_engine import CognitivePolicyEngine, TrustedBinding, request_digest
from policy_gate.engine import RefundPolicyEngine
from policy_gate.packs import build_demo_request

KEY = "test-only-pdf-integration-key"
ISSUER = "pdf-integration-test"
DOCS = [
 ("1706.03762v7.pdf", "bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697", "Attention Is All You Need"),
 ("tm9a6.0.pdf", "09dc49f7e772989faff49bf8d1b2d3e5fd416ab278ee8cdd694ce010d2b5a7c0", "Guidelines for Field-Measured Water-Quality Properties"),
]

@pytest.mark.parametrize("filename,sha,title", DOCS)
def test_pdf_to_decision(tmp_path, filename, sha, title):
    raw = (Path(os.environ["BURHAN_PDF_DIR"]) / filename).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == sha
    store = SQLiteEvidenceStore(str(tmp_path / "evidence.db"))
    source = dict(source_id=filename, source_event_id=filename + "-v1",
                  source_uri="fixture:" + filename, media_type="application/pdf")
    # The test host pins the bytes above. This is not publisher authentication.
    gateway = EvidenceIngestionGateway(store=store, issuer_key_id=ISSUER,
        signing_key=KEY, source_authenticator=lambda s: {
            "authenticated": s == source, "source_id": s["source_id"]},
        content_extractor=extract_text)
    request = build_demo_request("custom", "allow", ISSUER, KEY)
    case = request["case"]
    context = {k: case[k] for k in ("request_type", "transaction_id", "policy_id")}
    span = title
    expiry = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    kwargs = dict(evidence_id="pdf-evidence", premise_id="demo-premise-1",
                  source=source, evidence_span=span, scope=["document_title"],
                  polarity="support", expires_at=expiry, context_binding=context)
    gateway.ingest(raw, **kwargs)
    record = store.get_many(["pdf-evidence"])[0]
    assert record["content_sha256"] == sha
    assert store.audit()["integrity_valid"]
    wr = request["warrant_request"]
    wr["premises"][0].update(source_id=filename, evidence_span=span)
    wr["evidence_registry"] = [record]
    for claim in wr and request["ebi_transition"]["input_claims"] + [request["ebi_transition"]["output_claim"]]:
        claim["evidence_refs"] = ["pdf-evidence"]
    claim = "title:" + filename
    kernel = KnowledgeAccountabilityKernel()
    kernel.add_evidence("pdf-evidence", claim, sha, source_authenticated=True,
                        content_verified=True, scope=["document_title"])
    kernel.add_justification("title-rule", claim, evidence_ids=["pdf-evidence"],
                             rule_id="title-check", scope=["document_title"])
    digest = request_digest(request)
    binding = TrustedBinding(digest, kernel, claim, ("document_title",))
    engine = CognitivePolicyEngine(RefundPolicyEngine(HMACEvidenceRegistryVerifier({ISSUER: KEY})),
                                   {digest: binding}.get)
    result = engine.decide(request)
    assert result["kae_state"] == "SUPPORTED"
    assert result["decision"] == "ALLOW", result
    assert result["tii_journal"]
    kernel.add_evidence("opposition", claim, "test-opposition", polarity=Polarity.REFUTE,
                        source_authenticated=True, content_verified=True, scope=["document_title"])
    kernel.add_justification("refute", claim, evidence_ids=["opposition"], polarity=Polarity.REFUTE,
                             rule_id="test-refutation", scope=["document_title"])
    assert engine.decide(request)["decision"] == "BLOCK"
    with pytest.raises(EvidenceIngestionError, match="not present"):
        gateway.ingest(raw, **dict(kwargs, evidence_id="missing", evidence_span="nonexistent-unique-claim-xyz"))
    tampered = dict(record, content_sha256="0" * 64)
    wr["evidence_registry"] = [tampered]
    assert not HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request(wr).valid
