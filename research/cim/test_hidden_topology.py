import unittest

from hidden_topology import EVENT_RATE, episode
from synthetic import future_labels


class HiddenTopologyTests(unittest.TestCase):
    def test_generator_is_reproducible_and_graph_is_hidden(self):
        first = episode(20261221, steps=150, nodes=3)
        self.assertEqual(first, episode(20261221, steps=150, nodes=3))
        self.assertNotEqual(first, episode(20261222, steps=150, nodes=3))

        observations, resets, failures = first
        self.assertEqual(len(observations), 150)
        self.assertEqual(failures, [any(row) for row in resets])
        self.assertTrue(all(len(row) == 3 for row in observations + resets))
        self.assertGreater(EVENT_RATE, 0.0)
        self.assertLess(EVENT_RATE, 0.01)

    def test_future_labels_are_strictly_forward(self):
        _, _, failures = episode(19, steps=150, nodes=3)
        labels = future_labels(failures, 1)
        self.assertEqual(len(labels), len(failures) - 1)
        self.assertEqual(labels[0], failures[1])

    def test_prevalence_is_non_degenerate_at_long_horizons(self):
        episodes = [episode(seed, steps=150, nodes=3) for seed in range(3000, 3100)]
        for horizon in (15, 20, 30, 50):
            labels = [
                label
                for _, _, failures in episodes
                for label in future_labels(failures, horizon)
            ]
            prevalence = sum(labels) / len(labels)
            self.assertGreater(prevalence, 0.01, (horizon, prevalence))
            self.assertLess(prevalence, 0.30, (horizon, prevalence))


if __name__ == "__main__":
    unittest.main()
