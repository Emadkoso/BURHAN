import unittest
from .corpus_import import read_segments, group_words

class CorpusTests(unittest.TestCase):
    def test_segments(self):
        lines = ["# fixture", "LOCATION\tFORM\tTAG\tFEATURES",
                 "(1:1:1:2)\tx\tN\tROOT:x|GEN",
                 "(1:1:1:1)\ty\tP\tPREFIX"]
        rows = list(read_segments(lines, source="synthetic fixture"))
        words = group_words(rows)
        self.assertEqual([s.segment for s in words[(1,1,1)]], [1,2])
        self.assertEqual(rows[0].source, "synthetic fixture")

    def test_duplicate(self):
        row = "(1:1:1:1)\tx\tN\tGEN"
        with self.assertRaises(ValueError):
            list(read_segments([row,row], source="fixture"))

    def test_invalid(self):
        for row in ["bad", "(0:1:1:1)\tx\tN\tGEN"]:
            with self.assertRaises(ValueError):
                list(read_segments([row], source="fixture"))
        with self.assertRaises(ValueError):
            list(read_segments([], source=""))
