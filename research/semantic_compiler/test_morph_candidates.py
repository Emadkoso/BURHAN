import unittest
from .morph_candidates import analyze_word, constrain, analyze_tokens

class MorphTests(unittest.TestCase):
    def test_ambiguity(self):
        self.assertEqual(len(analyze_word("علم")), 3)
        self.assertEqual(len(constrain(analyze_word("علم"), pos="noun")), 2)

    def test_person(self):
        self.assertEqual(len(analyze_word("تقرأ")), 2)
        a = constrain(analyze_word("تقرأ"), features=(("person","2"),))
        self.assertEqual(len(a), 1)
        self.assertEqual(dict(a[0].features)["gender"], "m")

    def test_unknown(self):
        self.assertEqual(analyze_word("مجهول"), ())
        self.assertEqual(analyze_tokens(["علم","مجهول"])[1], ())

    def test_no_guess(self):
        self.assertEqual(constrain(analyze_word("علم"), pos="adjective"), ())
