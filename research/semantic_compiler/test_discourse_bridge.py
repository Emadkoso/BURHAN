import unittest
from .discourse_bridge import add_discourse
from .typed_relations import RelationStore

class DiscourseBridgeTests(unittest.TestCase):
    def setUp(self):
        self.store = RelationStore()

    def test_resolved_evidence(self):
        self.assertTrue(add_discourse(self.store, "a", "وصل أحمد. هو يحب خالد", "p1"))
        self.assertEqual(self.store.query("a", "أحمد يحب خالد"),
                         {"status": "SUPPORTED", "evidence": ["p1"]})
        self.assertEqual(self.store.query("b", "أحمد يحب خالد")["status"], "UNKNOWN")
        self.assertEqual(self.store.query("a", "خالد يحب أحمد")["status"], "UNKNOWN")

    def test_negation_conflict(self):
        add_discourse(self.store, "a", "وصل أحمد. هو يحب خالد", "p1")
        add_discourse(self.store, "a", "وصل أحمد. هو لا يحب خالد", "p2")
        self.assertEqual(self.store.query("a", "أحمد يحب خالد")["status"], "INCONSISTENT")

    def test_ambiguous_and_report_abstain(self):
        for s in ("وصل أحمد وخالد. هو يحب محمد",
                  "قال علي إن وصل أحمد. هو يحب خالد",
                  "وصل أحمد. هو يحب خالد؟",
                  "وصل سارة. هو يحب خالد"):
            with self.subTest(s=s):
                self.assertFalse(add_discourse(self.store, "a", s, "p"))
        self.assertEqual(self.store.facts, {})

    def test_gender_disambiguation(self):
        self.assertTrue(add_discourse(self.store, "a", "وصل أحمد وسارة. هو يحب خالد", "p"))
        self.assertEqual(self.store.query("a", "أحمد يحب خالد")["status"], "SUPPORTED")

    def test_feminine_agreement(self):
        self.assertTrue(add_discourse(self.store, "a", "وصل سارة وأحمد. هي لا تحب خالد", "p"))
        self.assertEqual(self.store.query("a", "سارة تحب خالد"),
                         {"status": "REFUTED", "evidence": ["p"]})
        self.assertEqual(self.store.query("a", "سارة يحب خالد")["status"], "UNKNOWN")
        self.assertEqual(self.store.query("a", "أحمد يحب خالد")["status"], "UNKNOWN")

    def test_required_metadata(self):
        with self.assertRaises(ValueError):
            add_discourse(self.store, "", "وصل أحمد. هو يحب خالد", "p")
        with self.assertRaises(ValueError):
            add_discourse(self.store, "a", "وصل أحمد. هو يحب خالد", "")

if __name__ == "__main__":
    unittest.main()
