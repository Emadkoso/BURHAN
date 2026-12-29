"""Regression tests for typed order inference; bounded grammar only."""
import unittest
from .typed_order import TypedOrderStore, parse_order


class TypedOrderTests(unittest.TestCase):
    def setUp(self):
        self.s = TypedOrderStore()

    def test_transitivity_and_evidence(self):
        self.s.add("room", "طول أ أكبر من طول ب", "1")
        self.s.add("room", "طول ب أكبر من طول ج", "2")
        r = self.s.query("room", "طول ج أصغر من طول أ")
        self.assertEqual(r["status"], "SUPPORTED")
        self.assertEqual(r["evidence"], ["1", "2"])

    def test_dimensions_and_scopes_are_isolated(self):
        self.s.add("room", "طول أ أكبر من طول ب", "1")
        self.assertEqual(self.s.query("room", "وزن أ أكبر من وزن ب")["status"], "UNKNOWN")
        self.assertEqual(self.s.query("other", "طول أ أكبر من طول ب")["status"], "UNKNOWN")

    def test_negative_conflict(self):
        self.s.add("room", "وزن أ أكبر من وزن ب", "1")
        self.s.add("room", "وزن أ ليس أكبر من وزن ب", "2")
        r = self.s.query("room", "وزن أ أكبر من وزن ب")
        self.assertEqual(r["status"], "INCONSISTENT")
        self.assertEqual(set(r["evidence"]), {"1", "2"})

    def test_cycle(self):
        self.s.add("room", "طول أ أكبر من طول ب", "1")
        self.s.add("room", "طول ب أكبر من طول أ", "2")
        self.assertEqual(self.s.query("room", "طول أ أكبر من طول ب")["status"], "INCONSISTENT")

    def test_uncertain_and_reported_are_not_premises(self):
        self.assertFalse(self.s.add("room", "ربما طول أ أكبر من طول ب", "1"))
        self.assertFalse(self.s.add("room", "قال خالد إن طول أ أكبر من طول ب", "2"))
        self.assertEqual(self.s.query("room", "طول أ أكبر من طول ب")["status"], "UNKNOWN")

    def test_unsupported_and_self(self):
        self.assertIsNone(parse_order("طول أ يساوي طول ب"))
        self.assertIsNone(parse_order("طول أ أكبر من طول أ"))
        self.assertIsNone(parse_order("طول أ أكبر من وزن ب"))

    def test_negation_does_not_imply_reverse(self):
        self.s.add("room", "طول أ ليس أكبر من طول ب", "1")
        self.assertEqual(self.s.query("room", "طول ب أكبر من طول أ")["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
