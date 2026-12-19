import unittest
from core import step, soft_threshold, contraction_bound, ResetMemory


class TestCIM(unittest.TestCase):
    def test_signed(self):
        self.assertEqual(soft_threshold(-2, 0.5), -1.5)
        self.assertEqual(soft_threshold(0.1, 0.5), 0)
        self.assertEqual(soft_threshold(2, 0.5), 1.5)

    def test_synchronous(self):
        self.assertEqual(step([1, 2], [[0, 1], [1, 0]], [0, 0], [0, 0],
                              alpha=0, beta=1, gamma=0, threshold=0), [2, 1])

    def test_bound(self):
        self.assertAlmostEqual(contraction_bound([[0, -1], [1, 0]], 0.2, 0.3), 0.5)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            soft_threshold(1, -1)
        with self.assertRaises(ValueError):
            step([1], [[0, 1]], [0], [0], alpha=0, beta=0, gamma=0, threshold=0)

    def test_observed_reset(self):
        m = ResetMemory(0.5)
        self.assertEqual(m.update(2), 2)
        self.assertEqual(m.update(1), 2)
        self.assertEqual(m.update(99, reset=True), 0)
        self.assertEqual(m.update(1), 1)


if __name__ == "__main__":
    unittest.main()
