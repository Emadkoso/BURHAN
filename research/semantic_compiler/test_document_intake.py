import unittest
from .document_intake import audit_text
from .scope import Scope

class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("document", "age")

    def test_chain_and_offsets(self):
        s = "أحمد أكبر من خالد\nخالد أكبر من محمد\nهل أحمد أكبر من محمد؟"
        rows = audit_text(s, self.scope)
        self.assertEqual(rows[-1].status, "SUPPORTED")
        self.assertEqual(rows[-1].evidence, ("line:1", "line:2"))
        for row in rows:
            self.assertEqual(s[row.start:row.end], row.text)

    def test_report_and_uncertainty_not_premises(self):
        for line in ("قال خالد إن أحمد أكبر من محمد", "ربما أحمد أكبر من محمد",
                     "أحمد ليس أكبر من محمد", "الطقس جميل"):
            rows = audit_text(line + "\nهل أحمد أكبر من محمد؟", self.scope)
            self.assertEqual(rows[0].role, "unassigned")
            self.assertEqual(rows[1].status, "UNKNOWN")

    def test_conflict(self):
        rows = audit_text("أحمد أكبر من خالد\nخالد أكبر من أحمد\nهل أحمد أكبر من خالد؟", self.scope)
        self.assertEqual(rows[-1].status, "INCONSISTENT")

    def test_questions_are_not_facts(self):
        rows = audit_text("هل أحمد أكبر من خالد؟\nهل أحمد أكبر من خالد؟", self.scope)
        self.assertEqual(rows[-1].status, "UNKNOWN")

    def test_scope_and_empty(self):
        self.assertEqual(audit_text("", self.scope), ())
        with self.assertRaises(TypeError):
            audit_text("أحمد", None)

if __name__ == "__main__":
    unittest.main()
