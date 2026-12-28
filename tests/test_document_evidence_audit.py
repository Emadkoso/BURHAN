import unittest
from burhan.al_mizan import EvidenceItem
from burhan.document_evidence_audit import audit_with_evidence
from burhan.verification import SemanticVerdict

class DocumentEvidenceAuditTests(unittest.TestCase):
    def test_no_evidence_is_not_truth_verdict(self):
        r = audit_with_evidence(["The sample contains useful data."])
        self.assertEqual(r["evidence_status"], "not_verified")
        self.assertEqual(r["claim_verifications"][0]["verification"]["rejection_reason"],
                         "no_evidence_bound_to_exact_claim")

    def test_unverified_quote_cannot_pass(self):
        claim = "The sample contains useful data."
        item = EvidenceItem("e1", "source", claim, 0.99, False, claim=claim, stance="support")
        r = audit_with_evidence([claim], {"C1": [item]},
                                 semantic_checker=lambda c, q: SemanticVerdict.SUPPORTS)
        self.assertNotEqual(r["claim_verifications"][0]["verification"]["status"], "accepted")

    def test_verified_evidence_requires_semantic_checker(self):
        claim = "The sample contains useful data."
        item = EvidenceItem("e1", "source", claim, 0.99, True, claim=claim, stance="support")
        r = audit_with_evidence([claim], {"C1": [item]})
        self.assertEqual(r["claim_verifications"][0]["verification"]["status"], "capability_limited")
        r = audit_with_evidence([claim], {"C1": [item]},
                                 semantic_checker=lambda c, q: SemanticVerdict.SUPPORTS)
        self.assertEqual(r["claim_verifications"][0]["verification"]["status"], "accepted")

    def test_unknown_ids_rejected(self):
        with self.assertRaises(ValueError):
            audit_with_evidence(["The sample contains useful data."], {"C9": []})

if __name__ == "__main__":
    unittest.main()
