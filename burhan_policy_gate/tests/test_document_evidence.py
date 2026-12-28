"""Document-derived evidence fixtures, not full PDF ingestion.

Source PDFs: arXiv 1706.03762v7 and USGS TM 9-A6.0 v1.1.
Only short title excerpts are included; hashes identify the local source copies.
"""
import unittest
from test_policy_gate import ISSUER, KEY  # initializes package import path
from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel, Polarity
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier
from policy_gate.cognitive_engine import CognitivePolicyEngine, TrustedBinding, request_digest
from policy_gate.engine import RefundPolicyEngine
from policy_gate.packs import build_demo_request

DOCUMENTS = (
    ("1706.03762v7.pdf", "bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697", "Attention Is All You Need"),
    ("tm9a6.0.pdf", "09dc49f7e772989faff49bf8d1b2d3e5fd416ab278ee8cdd694ce010d2b5a7c0", "Guidelines for Field-Measured Water-Quality Properties"),
)

class DocumentEvidenceTests(unittest.TestCase):
    def test_document_title_claims_and_conflict(self):
        for filename, digest, title in DOCUMENTS:
            with self.subTest(document=filename):
                request = build_demo_request("custom", "allow", ISSUER, KEY)
                claim = "The document " + filename + " has title " + title
                kernel = KnowledgeAccountabilityKernel()
                kernel.add_evidence("title", claim, digest, source_authenticated=True,
                                    content_verified=True, scope=["document_title"])
                kernel.add_justification("j", claim, evidence_ids=["title"],
                                         rule_id="title-check", scope=["document_title"])
                h = request_digest(request)
                binding = TrustedBinding(h, kernel, claim, ("document_title",))
                base = RefundPolicyEngine(HMACEvidenceRegistryVerifier({ISSUER: KEY}))
                engine = CognitivePolicyEngine(base, {h: binding}.get)
                result = engine.decide(request)
                self.assertEqual(result["kae_state"], "SUPPORTED")
                self.assertTrue(result["tii_journal"])
                kernel.add_evidence("opposition", claim, "independent-test-fixture",
                    polarity=Polarity.REFUTE, source_authenticated=True,
                    content_verified=True, scope=["document_title"])
                kernel.add_justification("jr", claim, evidence_ids=["opposition"],
                    polarity=Polarity.REFUTE, rule_id="refutation-test", scope=["document_title"])
                result = engine.decide(request)
                self.assertEqual(result["kae_state"], "CONFLICT")
                self.assertEqual(result["decision"], "BLOCK")
                self.assertIn("KAE_CONFLICT", result["reason_codes"])
                changed = dict(request, request_id=request["request_id"] + "-changed")
                self.assertEqual(engine.decide(changed)["kae_state"], "UNKNOWN")

if __name__ == "__main__":
    unittest.main()
