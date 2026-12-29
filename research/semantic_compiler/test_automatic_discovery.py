import unittest
from .automatic_discovery import discover


class DiscoveryTests(unittest.TestCase):
    def test_claim_query(self):
        rows = discover("وصل علي. هو يحب عمر\nعلي يحب عمر؟", "doc")
        self.assertEqual(rows[1]["status"], "SUPPORTED")
        self.assertEqual(rows[1]["evidence"], ["line:1"])

    def test_conflict(self):
        rows = discover("علي يحب عمر\nعلي لا يحب عمر\nعلي يحب عمر؟", "doc")
        self.assertEqual(rows[2]["status"], "INCONSISTENT")
        self.assertEqual(set(rows[2]["evidence"]), {"line:1", "line:2"})

    def test_questions_are_not_claims(self):
        rows = discover("علي يحب عمر؟\nعلي يحب عمر؟", "doc")
        self.assertEqual([r["status"] for r in rows], ["UNKNOWN", "UNKNOWN"])

    def test_report_and_ambiguity_abstain(self):
        rows = discover("قال خالد إن علي يحب عمر\nوصل علي وعمر. هو يحب خالد\nعلي يحب عمر؟", "doc")
        self.assertEqual([r["status"] for r in rows], ["UNSUPPORTED", "UNSUPPORTED", "UNKNOWN"])

    def test_offsets_and_no_cross_document(self):
        text = "علي يحب عمر\r\nعلي يحب عمر؟"
        rows = discover(text, "A")
        for row in rows:
            self.assertEqual(text[row["start"]:row["end"]], row["text"])
        self.assertEqual(discover("علي يحب عمر؟", "B")[0]["status"], "UNKNOWN")

    def test_reversed_relation(self):
        rows = discover("علي يحب عمر\nعمر يحب علي؟", "doc")
        self.assertEqual(rows[1]["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
