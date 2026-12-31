import unittest
from research.v28_active_inquiry import next_question, inquire, update


class ActiveInquiryTests(unittest.TestCase):
    def test_select_disagreement(self):
        q = next_question([lambda x: x, lambda x: -x], [0, 1, 2])
        self.assertEqual(q.point, 2)

    def test_oracle_budget(self):
        calls = []
        def oracle(x):
            calls.append(x)
            return x
        status, survivors, log = inquire([lambda x: x, lambda x: -x], [0, 1, 2], oracle, 1)
        self.assertEqual(status, "SINGLE_SURVIVOR")
        self.assertEqual(calls, [2])
        self.assertEqual(len(log), 1)

    def test_mismatch(self):
        status, _, _ = inquire([lambda x: x, lambda x: -x], [1], lambda x: 8, 1)
        self.assertEqual(status, "MODEL_MISMATCH")

    def test_indistinguishable(self):
        status, _, log = inquire([lambda x: x, lambda x: x*x], [0, 1], lambda x: x, 2)
        self.assertEqual(status, "UNRESOLVED")
        self.assertEqual(log, [])

    def test_tolerance(self):
        self.assertEqual(len(update([lambda x: x], 1, 1.1, 0.2)), 1)
        with self.assertRaises(ValueError):
            update([], 1, 1, -1)


if __name__ == "__main__":
    unittest.main()
