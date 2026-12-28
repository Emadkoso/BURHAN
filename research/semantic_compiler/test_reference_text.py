import unittest
from .reference_text import analyze

class ReferenceTextTests(unittest.TestCase):
    def test_ambiguous(self):
        m, r = analyze("وصل أحمد إلى خالد. هو متعب")
        self.assertEqual(len(m), 2)
        self.assertEqual(r[0].result.status, "AMBIGUOUS")
        self.assertEqual(r[0].result.candidates, tuple(x.id for x in m))

    def test_single_not_certified(self):
        m, r = analyze("وصل أحمد. هو متعب")
        self.assertEqual(r[0].result.status, "POSSIBLE")

    def test_gender(self):
        m, r = analyze("وصل أحمد وسارة. هي متعبة")
        # Attached conjunction is not recognized: no false completeness.
        self.assertEqual(len(m), 1)
        self.assertEqual(r[0].result.status, "UNKNOWN")

    def test_explicit_name(self):
        m, r = analyze("أحمد ثم سارة. هي متعبة")
        self.assertEqual(r[0].result.candidates, (m[1].id,))
        self.assertEqual(r[0].result.excluded, (m[0].id,))

    def test_order_and_offsets(self):
        s = "هو متعب. أحمد حاضر."
        m, r = analyze(s)
        self.assertEqual(r[0].result.status, "UNKNOWN")
        self.assertEqual(s[m[0].position:m[0].position+4], "أحمد")

    def test_no_attached_pronoun_claim(self):
        m, r = analyze("قال إنه متعب")
        self.assertEqual(r, ())

    def test_invalid_scope(self):
        with self.assertRaises(ValueError):
            analyze("أحمد", "")

if __name__ == "__main__":
    unittest.main()
