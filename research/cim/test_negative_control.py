import unittest

from negative_control import EVENT_RATE, dataset, episode


class NegativeControlTests(unittest.TestCase):
    def test_reproducible_and_event_stream_does_not_change_observations(self):
        first = episode(77)
        self.assertEqual(first, episode(77))
        obs, resets, events = first
        self.assertEqual(len(obs), len(resets))
        self.assertEqual(len(obs), len(events))
        self.assertTrue(all(not any(row) for row in resets))
        self.assertTrue(all(len(row) == 3 for row in obs))
        self.assertTrue(all(event in (0, 1) for event in events))
        self.assertGreater(EVENT_RATE, 0.0)
        self.assertLess(EVENT_RATE, 0.1)

    def test_event_sequence_is_independent_of_observation_seed_stream(self):
        obs_a, reset_a, _ = episode(77)
        obs_b, reset_b, _ = episode(78)
        self.assertNotEqual(obs_a, obs_b)
        self.assertEqual(reset_a, reset_b)

    def test_next_step_dataset_alignment(self):
        groups = dataset([100], 1)
        x, y = groups[0]
        self.assertEqual(len(x), len(y))
        self.assertEqual(len(y), 176)


if __name__ == "__main__":
    unittest.main()
