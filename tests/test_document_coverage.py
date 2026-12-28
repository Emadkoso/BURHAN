import unittest
from burhan.document_audit import audit_pages

class DocumentCoverageTests(unittest.TestCase):
    def test_skipped_segments_are_reported(self):
        r = audit_pages(["Short. Is this a question? The sample contains data."])
        self.assertEqual(r["coverage"]["candidate_count"], 1)
        self.assertEqual(r["coverage"]["skipped_short_segments"], 1)
        self.assertEqual(r["coverage"]["skipped_question_segments"], 1)
        self.assertFalse(r["coverage"]["exhaustive"])

if __name__ == "__main__":
    unittest.main()
