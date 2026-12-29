import unittest
from .document_audit_v1 import audit


class DocumentAuditV1Tests(unittest.TestCase):
    def test_coreference(self):
        rows = audit("وصل علي. هو يحب عمر. علي يحب عمر؟", "d")
        self.assertEqual(rows[-1]["status"], "SUPPORTED")
        self.assertEqual(rows[1]["resolution"]["subject"], "علي")

    def test_ambiguous(self):
        rows = audit("وصل علي وعمر. هو يحب خالد. علي يحب خالد؟", "d")
        self.assertEqual(rows[-1]["status"], "UNKNOWN")

    def test_transitive_order(self):
        rows = audit("طول علي أكبر من طول عمر. طول عمر أكبر من طول خالد. طول علي أكبر من طول خالد؟", "d")
        self.assertEqual(rows[-1]["order_result"]["status"], "SUPPORTED")

    def test_no_cross_dimension(self):
        rows = audit("طول علي أكبر من طول عمر. وزن علي أكبر من وزن عمر؟", "d")
        self.assertEqual(rows[-1]["status"], "UNKNOWN")

    def test_conflict(self):
        rows = audit("علي يحب عمر. علي لا يحب عمر. علي يحب عمر؟", "d")
        self.assertEqual(rows[-1]["status"], "INCONSISTENT")
        self.assertEqual(len(rows[-1]["evidence"]), 2)

    def test_report_and_question(self):
        rows = audit("قال خالد: علي يحب عمر.\n\nعلي يحب عمر؟", "d")
        self.assertEqual(rows[-1]["status"], "UNKNOWN")
        self.assertEqual(audit("علي يحب عمر؟", "other")[0]["status"], "UNKNOWN")

    def test_no_cross_paragraph_coreference(self):
        rows = audit("وصل علي.\n\nهو يحب عمر. علي يحب عمر؟", "d")
        self.assertEqual(rows[-1]["status"], "UNKNOWN")
