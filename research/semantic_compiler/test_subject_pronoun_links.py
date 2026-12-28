import unittest
from .subject_pronoun_links import analyze_links

class LinkTests(unittest.TestCase):
    def test_overlap_not_identity(self):
        r = analyze_links("أحمد ثم خالد. عاد إلى منزله")
        self.assertEqual(len(r), 1)
        self.assertEqual(len(r[0].shared_candidates), 2)
        self.assertEqual(r[0].status, "UNRESOLVED")

    def test_single_not_proof(self):
        r = analyze_links("أحمد. عاد إلى منزله")
        self.assertEqual(len(r[0].shared_candidates), 1)
        self.assertEqual(r[0].status, "UNRESOLVED")

    def test_sentence_boundary(self):
        self.assertEqual(analyze_links("أحمد. عاد. منزله"), ())

    def test_no_verb(self):
        self.assertEqual(analyze_links("أحمد وكتابه"), ())

    def test_overt_not_invented(self):
        r = analyze_links("عاد أحمد إلى منزله")
        self.assertEqual(r[0].status, "UNRESOLVED")
        self.assertEqual(r[0].subject_candidates, ())

if __name__ == "__main__":
    unittest.main()
