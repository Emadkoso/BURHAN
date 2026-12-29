import unittest
from .bounded_coreference import resolve

class BoundedCoreferenceTests(unittest.TestCase):
    def test_unique_antecedent(self):
        self.assertEqual(resolve("وصل أحمد. هو يحب خالد"), "أحمد يحب خالد")

    def test_ambiguous_or_unsupported(self):
        for text in ("وصل أحمد وخالد. هو يحب محمد",
                     "وصل أحمد. هو يحب أحمد",
                     "وصل سارة. هي يحب خالد",
                     "قال علي إن وصل أحمد. هو يحب خالد",
                     "وصل أحمد. هو يحب خالد؟",
                     "هو يحب خالد"):
            self.assertIsNone(resolve(text), text)

    def test_no_guess_between_two_people(self):
        self.assertIsNone(resolve("وصل أحمد إلى خالد. هو يحب علي"))

if __name__ == "__main__":
    unittest.main()
