import unittest
from .document_benchmark import run

class BenchmarkTests(unittest.TestCase):
    def test_authored_cases(self):
        result = run()
        self.assertEqual(result["total"], 8)
        self.assertEqual(result["passed"], result["total"], result["cases"])
