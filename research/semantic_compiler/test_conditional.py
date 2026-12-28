import unittest
from .conditional import extract

class ConditionalTests(unittest.TestCase):
    def test_extract(self):
        c = extract("إذا أحمد أكبر من خالد، فإن محمد أصغر من عمر")
        self.assertIsNotNone(c)
        self.assertEqual((c.antecedent.left, c.antecedent.right), ("أحمد", "خالد"))
        self.assertEqual((c.consequent.left, c.consequent.right), ("عمر", "محمد"))

    def test_negation_preserved(self):
        c = extract("إذا أحمد ليس أكبر من خالد، فإن محمد أكبر من عمر")
        self.assertTrue(c.antecedent.negated)

    def test_no_unsupported_scope(self):
        for s in ["إذا أحمد أكبر من خالد، فإن ربما محمد أكبر من عمر",
                  "إذا قال أحمد إن خالد أكبر من عمر، فإن محمد أكبر من عمر",
                  "إذا أحمد أكبر من خالد، فإن محمد أكبر من عمر؟",
                  "أحمد أكبر من خالد", "إذا أحمد أكبر من خالد"]:
            self.assertIsNone(extract(s), s)

    def test_no_fact_inference(self):
        c = extract("إذا أحمد أكبر من خالد، فإن محمد أكبر من عمر")
        self.assertFalse(hasattr(c, "truth"))

if __name__ == "__main__":
    unittest.main()
