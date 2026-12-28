import unittest
from .attached_pronouns import analyze_attached

class AttachedTests(unittest.TestCase):
    def test_possessive(self):
        r = analyze_attached("أحمد ثم سارة. كتابها")
        self.assertEqual((r[0].host, r[0].gender), ("كتاب", "f"))
        self.assertEqual(r[0].result.status, "POSSIBLE")

    def test_ambiguous(self):
        r = analyze_attached("أحمد ثم خالد. منزله")
        self.assertEqual(r[0].result.status, "AMBIGUOUS")

    def test_no_candidate(self):
        self.assertEqual(analyze_attached("كتابه")[0].result.status, "UNKNOWN")

    def test_no_arbitrary_suffix(self):
        self.assertEqual(analyze_attached("عبدالله كتابون"), ())

    def test_object(self):
        r = analyze_attached("أحمد قرأه")
        self.assertEqual(r[0].host, "قرأ")

    def test_number(self):
        self.assertEqual(analyze_attached("كتابهما")[0].number, "du")

    def test_scope(self):
        with self.assertRaises(ValueError):
            analyze_attached("كتابه", "")

if __name__ == "__main__":
    unittest.main()
