import unittest
from .bounded_discourse import resolve_discourse

class DiscourseTests(unittest.TestCase):
    def test_unique(self):
        r = resolve_discourse("وصل أحمد. هو يحب خالد")
        self.assertEqual((r.subject, r.object, r.negated), ("أحمد", "خالد", False))

    def test_gender_and_negation(self):
        r = resolve_discourse("وصل أحمد وسارة. هي لا تحب خالد")
        self.assertEqual((r.subject, r.object, r.negated), ("سارة", "خالد", True))

    def test_ambiguous(self):
        self.assertIsNone(resolve_discourse("وصل أحمد وخالد. هو يحب محمد"))

    def test_unsupported(self):
        for s in ("وصل أحمد. هي يحب خالد", "وصل أحمد. هو يحب أحمد",
                  "قال علي إن وصل أحمد. هو يحب خالد", "وصل أحمد. هو يحب خالد؟",
                  "وصل أحمد إلى خالد. هو يحب علي", "هو يحب خالد"):
            self.assertIsNone(resolve_discourse(s), s)

    def test_no_candidate(self):
        self.assertIsNone(resolve_discourse("وصل سارة. هو يحب خالد"))

if __name__ == "__main__":
    unittest.main()
