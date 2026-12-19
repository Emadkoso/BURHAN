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

    def test_observation_and_event_prng_streams_are_disjoint(self):
        obs_a, resets_a, events_a = episode(77, event_seed=500)
        obs_b, resets_b, events_b = episode(78, event_seed=500)
        self.assertNotEqual(obs_a, obs_b)
        self.assertEqual(events_a, events_b)
        self.assertEqual(resets_a, resets_b)

        obs_c, resets_c, events_c = episode(77, event_seed=501)
        self.assertEqual(obs_a, obs_c)
        self.assertEqual(resets_a, resets_c)
        self.assertNotEqual(events_a, events_c)

    def test_next_step_dataset_alignment(self):
        groups = dataset([100], 1)
        x, y = groups[0]
        self.assertEqual(len(x), len(y))
        self.assertEqual(len(y), 176)

    def test_dataset_honors_requested_episode_length(self):
        groups = dataset([100], 1, steps=30)
        x, y = groups[0]
        self.assertEqual(len(x), len(y))
        self.assertEqual(len(y), 26)


if __name__ == "__main__":
    unittest.main()
