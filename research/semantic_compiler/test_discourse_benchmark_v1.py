import unittest
from .discourse_benchmark_v1 import evaluate, CASES

class FrozenDiscourseBenchmark(unittest.TestCase):
    def test_labels_and_evidence(self):
        rows = evaluate()
        self.assertEqual(len(rows), len(CASES))
        for case, row in zip(CASES, rows):
            with self.subTest(case=case):
                self.assertEqual(row["actual"], row["expected"])
                self.assertEqual(row["evidence"], [] if row["expected"] == "UNKNOWN" else ["line:1"])
