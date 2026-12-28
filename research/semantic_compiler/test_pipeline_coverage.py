import unittest
from .pipeline_coverage import report

class CoverageTests(unittest.TestCase):
    def test_counts_and_unknown_spans(self):
        r = report(["يقرأ أحمد كتاب", "يقرأ سارة كتاب", "يقرأ أحمد قصة"])
        self.assertEqual(r["counts"], {"CANDIDATES": 1, "NO_MATCH": 1, "UNSUPPORTED": 1})
        a, b = r["items"][2]["unknown_spans"][0]
        self.assertEqual(r["items"][2]["text"][a:b], "قصة")
    def test_empty(self):
        self.assertEqual(sum(report([])["counts"].values()), 0)
