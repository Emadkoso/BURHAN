import unittest
from .discourse_document import audit_discourse

class DiscourseDocumentTests(unittest.TestCase):
    def test_evidence_and_conflict(self):
        text = ("وصل أحمد. هو يحب خالد\n"
                "أحمد يحب خالد\n"
                "وصل أحمد. هو لا يحب خالد\n"
                "أحمد يحب خالد")
        rows = audit_discourse(text, "doc", {1:"premise", 2:"query", 3:"premise", 4:"query"})
        self.assertEqual(rows[1]["status"], "INCONSISTENT")
        self.assertEqual(rows[1]["evidence"], ["line:1", "line:3"])
        self.assertEqual(rows[3]["status"], "INCONSISTENT")

    def test_no_evidence_from_unassigned_or_ambiguous(self):
        text = ("وصل أحمد وخالد. هو يحب محمد\n"
                "وصل أحمد. هو يحب خالد\n"
                "أحمد يحب خالد")
        rows = audit_discourse(text, "doc", {1:"premise", 3:"query"})
        self.assertEqual(rows[0]["status"], "UNSUPPORTED_PREMISE")
        self.assertEqual(rows[1]["status"], "UNASSIGNED")
        self.assertEqual(rows[2]["status"], "UNKNOWN")

    def test_separate_documents(self):
        a = audit_discourse("وصل أحمد. هو يحب خالد\nأحمد يحب خالد", "a",
                            {1:"premise", 2:"query"})
        b = audit_discourse("أحمد يحب خالد", "b", {1:"query"})
        self.assertEqual(a[1]["status"], "SUPPORTED")
        self.assertEqual(b[0]["status"], "UNKNOWN")

    def test_invalid_roles(self):
        for roles in ({0:"premise"}, {2:"query"}, {1:"unknown"}, {True:"query"}):
            with self.subTest(roles=roles), self.assertRaises(ValueError):
                audit_discourse("نص", "doc", roles)

if __name__ == "__main__":
    unittest.main()
