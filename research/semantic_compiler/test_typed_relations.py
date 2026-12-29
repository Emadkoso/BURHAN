import unittest
from .typed_relations import RelationStore, parse_relation

class TypedRelationsTests(unittest.TestCase):
    def setUp(self):
        self.s = RelationStore()

    def test_direction_and_evidence(self):
        self.s.add("doc", "أحمد يحب خالد", "p1")
        self.assertEqual(self.s.query("doc", "أحمد يحب خالد"),
                         {"status":"SUPPORTED","evidence":["p1"]})
        self.assertEqual(self.s.query("doc", "خالد يحب أحمد")["status"], "UNKNOWN")
        self.assertEqual(self.s.query("doc", "أحمد لا يحب خالد")["status"], "REFUTED")

    def test_conflict(self):
        self.s.add("doc", "أحمد يحب خالد", "p1")
        self.s.add("doc", "أحمد لا يحب خالد", "p2")
        self.assertEqual(self.s.query("doc", "أحمد يحب خالد")["status"], "INCONSISTENT")

    def test_scope(self):
        self.s.add("a", "المطر يسبب الفيضان", "p")
        self.assertEqual(self.s.query("b", "المطر يسبب الفيضان")["status"], "UNKNOWN")

    def test_causality_not_transitive(self):
        self.s.add("a", "المطر يسبب الفيضان", "p")
        self.s.add("a", "الفيضان يسبب الاحتراق", "q")
        self.assertEqual(self.s.query("a", "المطر يسبب الاحتراق")["status"], "UNKNOWN")

    def test_no_pronoun_or_question_or_report(self):
        for text in ("هو يحب خالد", "هل أحمد يحب خالد؟", "قال علي إن أحمد يحب خالد",
                     "ربما أحمد يحب خالد", "أحمد يحب خالد لأنه صديقه"):
            self.assertIsNone(parse_relation(text))
            self.assertFalse(self.s.add("a", text, "p"))

    def test_no_inferred_cause_from_sequence(self):
        self.assertFalse(self.s.add("a", "المطر ثم الفيضان", "p"))
        self.assertEqual(self.s.query("a", "المطر يسبب الفيضان")["status"], "UNKNOWN")

    def test_required_evidence(self):
        with self.assertRaises(ValueError):
            self.s.add("a", "أحمد يحب خالد", "")
        with self.assertRaises(ValueError):
            self.s.query("", "أحمد يحب خالد")

if __name__ == "__main__":
    unittest.main()
