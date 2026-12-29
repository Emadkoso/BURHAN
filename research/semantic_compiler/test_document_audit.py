import unittest
from .document_audit import audit_document
from .scope import Scope

class DocumentAuditTests(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("same-time", "age")

    def test_chain_and_offsets(self):
        s = "أحمد أكبر من خالد\nخالد أكبر من محمد\nأحمد أكبر من محمد\nمحمد أكبر من أحمد"
        rows = audit_document(s, self.scope, {1:"premise", 2:"premise", 3:"query", 4:"query"})
        self.assertEqual([r.status for r in rows], ["ACCEPTED_PREMISE","ACCEPTED_PREMISE","SUPPORTED","REFUTED"])
        self.assertEqual(rows[2].evidence, ("line:1","line:2"))
        for r in rows:
            self.assertEqual(s[r.start:r.end], r.text)

    def test_query_is_not_evidence(self):
        rows = audit_document("أحمد أكبر من خالد\nأحمد أكبر من خالد", self.scope, {1:"query",2:"query"})
        self.assertEqual([r.status for r in rows], ["UNKNOWN","UNKNOWN"])

    def test_unassigned_and_unsupported(self):
        rows = audit_document("ربما أحمد أكبر من خالد\nأحمد أكبر من خالد\nخالد أكبر من أحمد", self.scope, {1:"premise",3:"query"})
        self.assertEqual([r.status for r in rows], ["UNSUPPORTED_PREMISE","UNASSIGNED","UNKNOWN"])

    def test_inconsistent(self):
        rows = audit_document("أحمد أكبر من خالد\nخالد أكبر من أحمد\nمحمد أكبر من عمر", self.scope, {1:"premise",2:"premise",3:"query"})
        self.assertEqual(rows[2].status, "INCONSISTENT")

    def test_invalid_roles(self):
        with self.assertRaises(ValueError):
            audit_document("نص", self.scope, {2:"premise"})
        with self.assertRaises(TypeError):
            audit_document("نص", None, {})

    def test_negation_added_as_negative_only(self):
        rows = audit_document("أحمد ليس أكبر من خالد\nأحمد أكبر من خالد", self.scope, {1:"premise",2:"query"})
        self.assertEqual(rows[0].status, "ACCEPTED_PREMISE")
        self.assertEqual(rows[1].status, "REFUTED")
        self.assertEqual(rows[1].evidence, ("line:1",))
