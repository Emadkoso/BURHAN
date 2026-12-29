import unittest
from .morphology import analyze_morphology

class MorphologyTests(unittest.TestCase):
    def test_ambiguity(self):
        t = analyze_morphology("ذهب ذهبت")
        self.assertEqual(len(t[0].analyses), 2)
        self.assertEqual(len(t[1].analyses), 3)

    def test_offsets_and_vowels(self):
        s = "عَادَ أحمد إلى منزله"
        t = analyze_morphology(s)
        self.assertEqual(t[0].analyses[0].lemma, "عاد")
        for x in t:
            self.assertEqual(s[x.start:x.end], x.surface)

    def test_unknown(self):
        t = analyze_morphology("يستكشف")
        self.assertEqual(t[0].analyses, ())

    def test_possessive(self):
        t = analyze_morphology("منزلها")[0]
        self.assertEqual(t.analyses[0].features, ("possessive", "3", "f", "sg"))

    def test_empty_invalid(self):
        self.assertEqual(analyze_morphology(""), ())
        with self.assertRaises(TypeError):
            analyze_morphology(None)

if __name__ == "__main__":
    unittest.main()
