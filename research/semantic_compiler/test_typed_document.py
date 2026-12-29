import unittest
from .scope import Scope
from .typed_document import audit_typed_document


class TypedDocumentTests(unittest.TestCase):
    def test_mixed_dimensions_and_offsets(self):
        s = ("طول أ أكبر من طول ب\r\n"
             "طول ب أكبر من طول ج\n"
             "وزن ج أكبر من وزن أ\n"
             "طول أ أكبر من طول ج\n"
             "وزن أ أكبر من وزن ج\n")
        rows = audit_typed_document(s, Scope("sample", "test"),
                                     {1:"premise", 2:"premise", 3:"premise", 4:"query", 5:"query"})
        self.assertEqual(rows[3].status, "SUPPORTED")
        self.assertEqual(rows[3].evidence, ("line:1", "line:2"))
        self.assertEqual(rows[4].status, "REFUTED")
        for row in rows:
            self.assertEqual(s[row.start:row.end], row.text)

    def test_unassigned_and_reported_not_evidence(self):
        s = "طول أ أكبر من طول ب\nقال خالد إن طول أ أكبر من طول ب\nطول أ أكبر من طول ب"
        rows = audit_typed_document(s, Scope("sample", "test"), {2:"premise", 3:"query"})
        self.assertEqual(rows[0].status, "UNASSIGNED")
        self.assertEqual(rows[1].status, "UNSUPPORTED_PREMISE")
        self.assertEqual(rows[2].status, "UNKNOWN")

    def test_invalid_roles(self):
        with self.assertRaises(ValueError):
            audit_typed_document("x", Scope("a", "b"), {2:"premise"})

    def test_conflict_is_local_to_dimension(self):
        s = "طول أ أكبر من طول ب\nطول أ ليس أكبر من طول ب\nوزن أ أكبر من وزن ب\nوزن أ أكبر من وزن ب\nطول أ أكبر من طول ب"
        rows = audit_typed_document(s, Scope("a", "b"), {1:"premise",2:"premise",3:"premise",4:"query",5:"query"})
        self.assertEqual(rows[3].status, "SUPPORTED")
        self.assertEqual(rows[4].status, "INCONSISTENT")


if __name__ == "__main__":
    unittest.main()
