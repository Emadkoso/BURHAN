"""Regression cases, not an independent blind benchmark."""
import unittest
from .bounded_coreference import resolve

class CoreferenceAdversarialTests(unittest.TestCase):
    def test_unsupported_contexts_abstain(self):
        for case in (
            "قال أحمد إن خالد وصل. هو يحب محمد",
            "لم يصل أحمد. هو يحب خالد",
            "هل وصل أحمد؟ هو يحب خالد",
            "وصل أحمد أو خالد. هو يحب محمد",
            "وصل أحمد. هو لا يحب خالد",
            "وصل أحمد. هو يحب خالد؟",
            "وصل أحمد. هو يحب خالد. وصل محمد",
            "وصل أحمد. هي يحب خالد",
            "",
        ):
            with self.subTest(case=case):
                self.assertIsNone(resolve(case))

    def test_explicit_masculine_cases(self):
        self.assertEqual(resolve("وصل خالد. هو يحب محمد"), "خالد يحب محمد")
        self.assertEqual(resolve("وصل محمد. هو يحب علي"), "محمد يحب علي")

    def test_non_text_abstains(self):
        for value in (None, 42, [], {}):
            with self.subTest(value=value):
                self.assertIsNone(resolve(value))

if __name__ == "__main__":
    unittest.main()
