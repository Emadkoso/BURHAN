import unittest
from .order_graph import OrderGraph

class OrderGraphTests(unittest.TestCase):
    def setUp(self):
        self.g = OrderGraph("same age context")
        self.g.add("أحمد أكبر من خالد", "e1")
        self.g.add("خالد أكبر من محمد", "e2")

    def test_transitive(self):
        self.assertEqual(self.g.query("أحمد أكبر من محمد"),
                         {"status": "SUPPORTED", "evidence": ["e1", "e2"]})

    def test_reverse(self):
        self.assertEqual(self.g.query("محمد أكبر من أحمد")["status"], "REFUTED")

    def test_negation(self):
        self.assertEqual(self.g.query("أحمد ليس أكبر من محمد")["status"], "REFUTED")
        self.assertEqual(self.g.query("محمد ليس أكبر من أحمد")["status"], "SUPPORTED")

    def test_no_evidence(self):
        self.assertEqual(self.g.query("علي أكبر من محمد")["status"], "UNKNOWN")

    def test_uncertain(self):
        self.assertFalse(self.g.add("ربما محمد أكبر من أحمد", "e3"))
        self.assertFalse(self.g.add("قال علي إن محمد أكبر من أحمد", "e4"))
        self.assertTrue(self.g.add("محمد ليس أكبر من أحمد", "e5"))
        self.assertEqual(self.g.query("ربما أحمد أكبر من محمد")["status"], "UNKNOWN")

    def test_cycle(self):
        self.g.add("محمد أكبر من أحمد", "e3")
        result = self.g.query("أحمد أكبر من محمد")
        self.assertEqual(result["status"], "INCONSISTENT")
        self.assertEqual(set(result["evidence"]), {"e1", "e2", "e3"})

    def test_context_required(self):
        with self.assertRaises(ValueError):
            OrderGraph("")
        with self.assertRaises(ValueError):
            self.g.add("أحمد أكبر من خالد", "")
