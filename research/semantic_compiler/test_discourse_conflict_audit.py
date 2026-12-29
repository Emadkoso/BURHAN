"""Conflict/evidence regression tests for bounded discourse; not a blind benchmark."""
import unittest
from .discourse_document import audit_discourse
from .typed_relations import RelationStore
from .discourse_bridge import add_discourse


class DiscourseConflictAuditTests(unittest.TestCase):
    def test_opposed_premises_preserve_both_evidence_ids(self):
        text = "وصل علي. هو يحب عمر\nوصل علي. هو لا يحب عمر\nعلي يحب عمر"
        rows = audit_discourse(text, "doc", {1: "premise", 2: "premise", 3: "query"})
        self.assertEqual(rows[2]["status"], "INCONSISTENT")
        self.assertEqual(set(rows[2]["evidence"]), {"line:1", "line:2"})

    def test_scope_isolation(self):
        store = RelationStore()
        self.assertTrue(add_discourse(store, "A", "وصل علي. هو يحب عمر", "a:1"))
        self.assertEqual(store.query("B", "علي يحب عمر")["status"], "UNKNOWN")
        self.assertEqual(store.query("A", "علي يحب عمر")["status"], "SUPPORTED")

    def test_no_reversal(self):
        store = RelationStore()
        self.assertTrue(add_discourse(store, "A", "وصل علي. هو يحب عمر", "a:1"))
        self.assertEqual(store.query("A", "عمر يحب علي")["status"], "UNKNOWN")

    def test_report_is_not_a_premise(self):
        store = RelationStore()
        self.assertFalse(add_discourse(store, "A", "قال خالد إن علي يحب عمر", "a:1"))
        self.assertEqual(store.query("A", "علي يحب عمر")["status"], "UNKNOWN")

    def test_unassigned_lines_do_not_supply_evidence(self):
        rows = audit_discourse("وصل علي. هو يحب عمر\nعلي يحب عمر", "doc", {2: "query"})
        self.assertEqual(rows[0]["status"], "UNASSIGNED")
        self.assertEqual(rows[1]["status"], "UNKNOWN")

    def test_query_is_not_evidence(self):
        rows = audit_discourse("علي يحب عمر\nعلي يحب عمر", "doc", {1: "query", 2: "query"})
        self.assertEqual([r["status"] for r in rows], ["UNKNOWN", "UNKNOWN"])


if __name__ == "__main__":
    unittest.main()
