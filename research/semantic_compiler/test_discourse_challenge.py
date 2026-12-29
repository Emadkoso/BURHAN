"""Held-out style regression cases for bounded discourse; not a blind benchmark.

Expected labels are specified independently of the resolver implementation.
These cases test only the explicitly supported grammar and abstention.
"""
import unittest
from .discourse_document import audit_discourse


class DiscourseChallengeTests(unittest.TestCase):
    def test_cases(self):
        cases = [
            ("وصل خالد. هو يحب محمد", "خالد يحب محمد", "SUPPORTED"),
            ("وصل محمد. هو لا يحب عمر", "محمد يحب عمر", "REFUTED"),
            ("وصل أحمد وسارة. هو يحب خالد", "أحمد يحب خالد", "SUPPORTED"),
            ("وصل أحمد وخالد. هو يحب محمد", "أحمد يحب محمد", "UNKNOWN"),
            ("وصل أحمد وخالد. هو يحب محمد", "خالد يحب محمد", "UNKNOWN"),
            ("وصل سارة. هو يحب خالد", "سارة يحب خالد", "UNKNOWN"),
            ("وصل خالد. هو يحب خالد", "خالد يحب خالد", "UNKNOWN"),
            ("وصل خالد. هو يحب محمد؟", "خالد يحب محمد", "UNKNOWN"),
            ("وصل خالد. هو يحب محمد", "محمد يحب خالد", "UNKNOWN"),
            ("وصل خالد. هو يحب محمد", "خالد لا يحب محمد", "REFUTED"),
        ]
        for premise, query, expected in cases:
            with self.subTest(premise=premise, query=query):
                rows = audit_discourse(premise + "\n" + query, "challenge",
                                       {1: "premise", 2: "query"})
                self.assertEqual(rows[1]["status"], expected)
                if expected != "UNKNOWN":
                    self.assertEqual(rows[1]["evidence"], ["line:1"])

    def test_conflict_and_order(self):
        rows = audit_discourse(
            "خالد يحب محمد\nوصل خالد. هو يحب محمد\n"
            "وصل خالد. هو لا يحب محمد", "challenge",
            {1: "query", 2: "premise", 3: "premise"})
        self.assertEqual(rows[0]["status"], "INCONSISTENT")
        self.assertEqual(rows[0]["evidence"], ["line:2", "line:3"])


if __name__ == "__main__":
    unittest.main()
