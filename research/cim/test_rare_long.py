import unittest

from rare_long import EVENT_RATE, rare_episode
from synthetic import future_labels


class RareEventTests(unittest.TestCase):
    def test_generator_is_reproducible_and_has_rare_failures(self):
        first = rare_episode(20261219, steps=150, nodes=3)
        self.assertEqual(first, rare_episode(20261219, steps=150, nodes=3))
        self.assertNotEqual(first, rare_episode(20261220, steps=150, nodes=3))

        observations, resets, failures = first
        self.assertEqual(len(observations), 150)
        self.assertEqual(failures, [any(row) for row in resets])
        self.assertTrue(all(len(row) == 3 for row in observations + resets))
        self.assertGreater(EVENT_RATE, 0.0)
        self.assertLess(EVENT_RATE, 0.01)

    def test_rare_event_prevalence_is_not_degenerate_at_evaluated_horizons(self):
        episodes = [rare_episode(seed, steps=150, nodes=3) for seed in range(1000, 1100)]
        for horizon in (15, 20, 30, 50):
            labels = [
                label
                for _, _, failures in episodes
                for label in future_labels(failures, horizon)
            ]
            prevalence = sum(labels) / len(labels)
            self.assertGreater(prevalence, 0.01, (horizon, prevalence))
            self.assertLess(prevalence, 0.30, (horizon, prevalence))

    def test_future_labels_exclude_current_failure(self):
        _, _, failures = rare_episode(17, steps=150, nodes=3)
        labels = future_labels(failures, 1)
        self.assertEqual(len(labels), len(failures) - 1)
        self.assertEqual(labels[0], failures[1])


if __name__ == "__main__":
    unittest.main()
