"""Regression tests for explicit negative age constraints (bounded grammar)."""
import unittest
from research.semantic_compiler.order_graph import OrderGraph
from research.semantic_compiler.scope import Scope
from research.semantic_compiler.document_intake import audit_text

class NegativeOrderTests(unittest.TestCase):
    def test_negative_is_not_reverse(self):
        g = OrderGraph("same")
        self.assertTrue(g.add("أحمد ليس أكبر من خالد", "n"))
        self.assertEqual(g.query("أحمد أكبر من خالد")["status"], "REFUTED")
        self.assertEqual(g.query("أحمد ليس أكبر من خالد")["status"], "SUPPORTED")
        self.assertEqual(g.query("خالد أكبر من أحمد")["status"], "UNKNOWN")

    def test_conflict_via_transitive_path(self):
        g = OrderGraph("same")
        g.add("أحمد أكبر من خالد", "a")
        g.add("خالد أكبر من محمد", "b")
        g.add("أحمد ليس أكبر من محمد", "n")
        result = g.query("علي أكبر من عمر")
        self.assertEqual(result["status"], "INCONSISTENT")
        self.assertEqual(set(result["evidence"]), {"a", "b", "n"})

    def test_reverse_implies_negative(self):
        g = OrderGraph("same")
        g.add("خالد أكبر من أحمد", "a")
        self.assertEqual(g.query("أحمد ليس أكبر من خالد")["status"], "SUPPORTED")

    def test_intake_preserves_negative(self):
        rows = audit_text("أحمد ليس أكبر من خالد\nهل أحمد أكبر من خالد؟", Scope("same", "age"))
        self.assertEqual(rows[0].status, "ACCEPTED_PREMISE")
        self.assertEqual(rows[1].status, "REFUTED")
        self.assertEqual(rows[1].evidence, ("line:1",))

    def test_attributed_and_possible_excluded(self):
        g = OrderGraph("same")
        self.assertFalse(g.add("قال محمد إن أحمد ليس أكبر من خالد", "a"))
        self.assertFalse(g.add("ربما أحمد ليس أكبر من خالد", "b"))
        self.assertEqual(g.query("أحمد أكبر من خالد")["status"], "UNKNOWN")

if __name__ == "__main__":
    unittest.main()
