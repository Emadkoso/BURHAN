"""Metamorphic checks for bounded typed-order inference."""
import itertools
import unittest
from .typed_order import TypedOrderStore


class TypedOrderMetamorphicTests(unittest.TestCase):
    def test_dimension_renaming_preserves_results(self):
        results = []
        for noun in ("عمر", "طول", "وزن"):
            s = TypedOrderStore()
            s.add("s", f"{noun} أ أكبر من {noun} ب", "1")
            s.add("s", f"{noun} ب أكبر من {noun} ج", "2")
            results.append(s.query("s", f"{noun} ج أصغر من {noun} أ"))
        self.assertEqual(results, [{"status":"SUPPORTED", "evidence":["1","2"]}]*3)

    def test_premise_order_does_not_change_status(self):
        facts = [("طول أ أكبر من طول ب", "1"),
                 ("طول ب أكبر من طول ج", "2"),
                 ("طول ج أكبر من طول د", "3")]
        for perm in itertools.permutations(facts):
            s = TypedOrderStore()
            for text, eid in perm:
                s.add("s", text, eid)
            r = s.query("s", "طول أ أكبر من طول د")
            self.assertEqual(r["status"], "SUPPORTED")
            self.assertEqual(r["evidence"], ["1","2","3"])

    def test_unrelated_dimension_cannot_create_path(self):
        s = TypedOrderStore()
        s.add("s", "طول أ أكبر من طول ب", "1")
        s.add("s", "وزن ب أكبر من وزن ج", "2")
        self.assertEqual(s.query("s", "طول أ أكبر من طول ج")["status"], "UNKNOWN")

    def test_unsupported_text_does_not_enter_graph(self):
        s = TypedOrderStore()
        for text in ("هل طول أ أكبر من طول ب؟",
                     "إذا كان طول أ أكبر من طول ب",
                     "ليس صحيحا أن طول أ أكبر من طول ب"):
            self.assertFalse(s.add("s", text, "x"))
        self.assertEqual(s.query("s", "طول أ أكبر من طول ب")["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
