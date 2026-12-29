import unittest
from .document_audit_v1 import audit


class DocumentEvidenceTests(unittest.TestCase):
    def test_resolved_evidence_contains_antecedent(self):
        text = "وصل علي. هو يحب عمر. علي يحب عمر؟"
        rows = audit(text, "d")
        evidence = rows[-1]["evidence"]
        spans = [text[int(e.split(":")[1]):int(e.split(":")[2])] for e in evidence]
        self.assertTrue(any("وصل علي" in s for s in spans))
        self.assertTrue(any("هو يحب عمر" in s for s in spans))

    def test_reversal_and_negation(self):
        rows = audit("علي يحب عمر. علي لا يحب عمر؟ عمر يحب علي؟", "d")
        self.assertEqual(rows[1]["status"], "REFUTED")
        self.assertEqual(rows[2]["status"], "UNKNOWN")

    def test_conflict_not_truth(self):
        rows = audit("علي يحب عمر. علي لا يحب عمر. علي لا يحب عمر؟", "d")
        self.assertEqual(rows[-1]["status"], "INCONSISTENT")

    def test_no_cross_dimension(self):
        rows = audit("طول علي أكبر من طول عمر. وزن علي أكبر من وزن عمر؟", "d")
        self.assertEqual(rows[-1]["status"], "UNKNOWN")
