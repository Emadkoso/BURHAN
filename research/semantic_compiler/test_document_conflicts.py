"""Multi-line evidence and conflict regression tests."""
import unittest
from .document_intake import audit_text
from .scope import Scope

class DocumentConflictTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("document", "age")

    def test_direct_negation_conflict(self):
        rows = audit_text("أحمد أكبر من خالد\nأحمد ليس أكبر من خالد\nهل أحمد أكبر من خالد؟", self.scope)
        self.assertEqual(rows[-1].status, "INCONSISTENT")
        self.assertEqual(set(rows[-1].evidence), {"line:1", "line:2"})

    def test_transitive_conflict(self):
        rows = audit_text("أحمد أكبر من خالد\nخالد أكبر من محمد\nأحمد ليس أكبر من محمد\nهل أحمد أكبر من محمد؟", self.scope)
        self.assertEqual(rows[-1].status, "INCONSISTENT")
        self.assertEqual(set(rows[-1].evidence), {"line:1", "line:2", "line:3"})

    def test_report_and_possibility_do_not_conflict(self):
        rows = audit_text("أحمد أكبر من خالد\nربما أحمد ليس أكبر من خالد\nقال محمد إن أحمد ليس أكبر من خالد\nهل أحمد أكبر من خالد؟", self.scope)
        self.assertEqual(rows[-1].status, "SUPPORTED")
        self.assertEqual(rows[-1].evidence, ("line:1",))

    def test_blank_lines_preserve_offsets(self):
        s = "\nأحمد أكبر من خالد\n\nهل أحمد أكبر من خالد؟\n"
        rows = audit_text(s, self.scope)
        for row in rows:
            self.assertEqual(s[row.start:row.end], row.text)
        self.assertEqual(rows[-1].evidence, ("line:2",))

if __name__ == "__main__":
    unittest.main()
