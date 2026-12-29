import unittest
from .corpus_import import read_segments
from .coverage_check import check


def row(s, v, w, p):
    return f"({s}:{v}:{w}:{p})\\tX\\tN\\tF".replace("\\t", "\t")


class CoverageTests(unittest.TestCase):
    def report(self, rows):
        return check(read_segments(rows, source="synthetic"))

    def test_contiguous(self):
        r = self.report([row(1,1,1,1), row(1,1,1,2), row(1,1,2,1)])
        self.assertEqual(r["internal_gaps"], [])
        self.assertEqual(r["words_observed"], 2)

    def test_gaps_at_each_level(self):
        r = self.report([row(1,1,1,1), row(3,3,3,3)])
        self.assertEqual({i["level"] for i in r["internal_gaps"]},
                         {"sura", "verse", "word", "segment"})

    def test_empty(self):
        self.assertTrue(self.report([])["internal_gaps"])

    def test_tail_cannot_be_inferred(self):
        r = self.report([row(1,1,1,1)])
        self.assertEqual(r["internal_gaps"], [])
        self.assertIn("cannot detect", r["scope"])

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            self.report([row(1,1,1,1), row(1,1,1,1)])


if __name__ == "__main__":
    unittest.main()
