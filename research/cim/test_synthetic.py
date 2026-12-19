import unittest
from synthetic import episode, future_labels


class SyntheticTests(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(episode(17), episode(17))
        self.assertNotEqual(episode(17), episode(18))

    def test_shape_and_events(self):
        obs, resets, failures = episode(5, steps=100, nodes=3)
        self.assertEqual(len(obs), 100)
        self.assertTrue(all(len(row) == 3 for row in obs + resets))
        self.assertEqual(failures, [any(row) for row in resets])

    def test_future_only(self):
        self.assertEqual(future_labels([True, False, False, True], 2), [False, True])
        self.assertEqual(future_labels([True], 1), [])
        with self.assertRaises(ValueError):
            future_labels([True], 0)

    def test_invalid_dimensions(self):
        with self.assertRaises(ValueError):
            episode(1, nodes=1)
