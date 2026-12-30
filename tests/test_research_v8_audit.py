import unittest
from burhan_research_v8 import Model
from burhan_research_v8.audit import audit
from benchmarks.research_v8_blind import dataset

class AuditTests(unittest.TestCase):
    def test_bias_and_constant(self):
        result = audit(Model((), (1.0,)), [{"x": 1, "y": 2}, {"x": 1, "y": 4}], "y", ["x"])
        self.assertEqual(result["bias"], 2.0)
        self.assertEqual(result["mse"], 5.0)
        self.assertIsNone(result["residual_correlations"]["x"])

    def test_shift_only_in_test(self):
        train, val, test = dataset(1000, "shift")
        self.assertEqual((len(train), len(val), len(test)), (120, 60, 60))
        self.assertNotEqual(train, test)

    def test_reject_target_as_input(self):
        with self.assertRaises(ValueError):
            audit(Model((), (0.0,)), [{"y": 1}], "y", ["y"])

if __name__ == "__main__":
    unittest.main()
