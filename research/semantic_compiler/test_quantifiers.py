import unittest
from .quantifiers import Quantified, parse_quantified, evaluate

class QuantifierTests(unittest.TestCase):
    def q(self, kind, scope="default"):
        return Quantified("الطلاب", "حاضر", kind, scope)

    def test_parse(self):
        for text, kind in [("كل الطلاب حاضر", "all"),
                           ("بعض الطلاب حاضر", "some"),
                           ("لا أحد من الطلاب حاضر", "none"),
                           ("ليس كل الطلاب حاضر", "some_not")]:
            with self.subTest(text=text):
                self.assertEqual(parse_quantified(text).quantifier, kind)
        self.assertIsNone(parse_quantified("هل كل الطلاب حاضر؟"))
        self.assertIsNone(parse_quantified("ربما كل الطلاب حاضر"))

    def test_no_generalization(self):
        self.assertEqual(evaluate([self.q("some")], self.q("all")), "UNKNOWN")
        self.assertEqual(evaluate([self.q("all")], self.q("some")), "UNKNOWN")
        self.assertEqual(evaluate([self.q("none")], self.q("some_not")), "UNKNOWN")

    def test_contradictions(self):
        self.assertEqual(evaluate([self.q("all")], self.q("some_not")), "REFUTED")
        self.assertEqual(evaluate([self.q("none")], self.q("some")), "REFUTED")
        self.assertEqual(evaluate([self.q("some"), self.q("none")], self.q("all")), "INCONSISTENT")
        self.assertEqual(evaluate([self.q("all"), self.q("some_not")], self.q("all")), "INCONSISTENT")

    def test_empty_subject_possible(self):
        self.assertEqual(evaluate([self.q("all"), self.q("none")], self.q("some")), "REFUTED")
        self.assertEqual(evaluate([self.q("all"), self.q("none")], self.q("all")), "ENTAILED")

    def test_existence_and_scope(self):
        self.assertEqual(evaluate([self.q("all"), self.q("some")], self.q("some")), "ENTAILED")
        self.assertEqual(evaluate([self.q("some", "A")], self.q("some", "B")), "UNKNOWN")
        self.assertEqual(evaluate([self.q("some"), self.q("some_not")], self.q("all")), "REFUTED")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            self.q("unknown")

if __name__ == "__main__":
    unittest.main()
