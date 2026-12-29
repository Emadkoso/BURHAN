"""Evidence discipline regression examples inspired by Quranic principles.
These are synthetic Arabic examples, not an exegesis or validation of scripture.
"""
import unittest
from .typed_relations import RelationStore
from .typed_order import TypedOrderStore

class EvidenceDisciplineTests(unittest.TestCase):
    def test_report_is_not_fact(self):
        s = RelationStore()
        self.assertFalse(s.add("doc", "قال علي إن أحمد يحب خالد", "report"))
        self.assertEqual(s.query("doc", "أحمد يحب خالد")["status"], "UNKNOWN")

    def test_uncertainty_is_not_fact(self):
        s = RelationStore()
        self.assertFalse(s.add("doc", "ربما المطر يسبب الفيضان", "uncertain"))
        self.assertEqual(s.query("doc", "المطر يسبب الفيضان")["status"], "UNKNOWN")

    def test_no_evidence_no_conclusion(self):
        s = TypedOrderStore()
        self.assertEqual(s.query("doc", "عمر أحمد أكبر من عمر خالد")["status"], "UNKNOWN")

    def test_no_causal_leap(self):
        s = RelationStore()
        s.add("doc", "المطر يسبب الفيضان", "p1")
        s.add("doc", "الفيضان يسبب الاحتراق", "p2")
        self.assertEqual(s.query("doc", "المطر يسبب الاحتراق")["status"], "UNKNOWN")

    def test_evidence_trace(self):
        s = RelationStore()
        s.add("doc", "أحمد يحب خالد", "p1")
        self.assertEqual(s.query("doc", "أحمد يحب خالد")["evidence"], ["p1"])

if __name__ == "__main__":
    unittest.main()
