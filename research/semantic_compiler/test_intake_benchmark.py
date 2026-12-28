import unittest
from .intake_benchmark import run

class IntakeBenchmarkTests(unittest.TestCase):
    def test_authored_cases(self):
        result = run()
        failures = [r for r in result["cases"] if not r["passed"]]
        self.assertEqual(failures, [])
        self.assertEqual(result["total"], 8)

if __name__ == "__main__":
    unittest.main()
