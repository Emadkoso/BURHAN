import unittest
from .discourse_document import audit_discourse
from .typed_relations import RelationStore

class FeminineRelationsTests(unittest.TestCase):
    def test_matrix(self):
        for name in ("أحمد", "خالد", "محمد", "علي", "عمر"):
            for neg in ("", "لا "):
                with self.subTest(name=name, neg=neg):
                    premise = "وصل سارة و" + name + ". هي " + neg + "تحب خالد"
                    query = "سارة " + neg + "تحب خالد"
                    rows = audit_discourse(premise + "\n" + query, "doc", {1:"premise", 2:"query"})
                    self.assertEqual(rows[1]["status"], "SUPPORTED")
                    self.assertEqual(rows[1]["evidence"], ["line:1"])

    def test_conflict_and_scope(self):
        s = RelationStore()
        s.add("a", "سارة تحب خالد", "p")
        s.add("a", "سارة لا تحب خالد", "q")
        self.assertEqual(s.query("a", "سارة تحب خالد")["status"], "INCONSISTENT")
        self.assertEqual(s.query("b", "سارة تحب خالد")["status"], "UNKNOWN")
        self.assertEqual(s.query("a", "خالد يحب سارة")["status"], "UNKNOWN")

    def test_wrong_agreement(self):
        s = RelationStore()
        for sentence in ("سارة يحب خالد", "أحمد تحب خالد", "سارة لا يحب خالد"):
            self.assertFalse(s.add("a", sentence, "p"))

if __name__ == "__main__":
    unittest.main()
