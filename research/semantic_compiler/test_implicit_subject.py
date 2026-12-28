import unittest
from .implicit_subject import analyze_subjects

class ImplicitSubjectTests(unittest.TestCase):
    def test_candidate(self):
        r = analyze_subjects("أحمد. عاد إلى المنزل")
        self.assertEqual(r[0].status, "POSSIBLE")
        self.assertEqual(len(r[0].candidates), 1)

    def test_ambiguous(self):
        r = analyze_subjects("أحمد خالد. عاد إلى المنزل")
        self.assertEqual(r[0].status, "AMBIGUOUS")

    def test_overt(self):
        r = analyze_subjects("عاد أحمد إلى المنزل")
        self.assertEqual(r[0].status, "POSSIBLE_OVERT")

    def test_unknown(self):
        self.assertEqual(analyze_subjects("عاد إلى المنزل")[0].status, "UNKNOWN")

    def test_gender(self):
        self.assertEqual(analyze_subjects("سارة. عادت إلى المنزل")[0].status, "POSSIBLE")
        self.assertEqual(analyze_subjects("أحمد. عادت إلى المنزل")[0].status, "UNKNOWN")

    def test_invalid_scope(self):
        with self.assertRaises(ValueError):
            analyze_subjects("عاد", "")

if __name__ == "__main__":
    unittest.main()
