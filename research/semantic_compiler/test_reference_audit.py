import unittest
from .reference_audit import audit

class AuditTests(unittest.TestCase):
    def test_ambiguous(self):
        a = audit("أحمد ثم خالد. عاد إلى منزله")
        self.assertEqual(len(a.mentions), 2)
        self.assertEqual(len(a.links), 1)
        self.assertEqual(len(a.links[0].shared_candidates), 2)
        self.assertEqual(a.links[0].status, "UNRESOLVED")
        self.assertIn("CANDIDATES_NOT_ASSERTIONS", a.warnings)

    def test_overt(self):
        a = audit("عاد أحمد إلى منزله")
        self.assertEqual(a.subjects[0].status, "POSSIBLE_OVERT")
        self.assertEqual(a.links[0].subject_candidates, ())

    def test_unknown_not_certified(self):
        a = audit("سافر شخص مجهول إلى بيته")
        self.assertEqual(a.mentions, ())
        self.assertIn("UNRECOGNIZED_TEXT_NOT_CERTIFIED", a.warnings)

    def test_single_is_not_proof(self):
        a = audit("أحمد. عاد إلى منزله")
        self.assertEqual(a.attached[0].result.status, "POSSIBLE")
        self.assertEqual(a.links[0].status, "UNRESOLVED")

    def test_original_offsets(self):
        s = "أحمد. عاد إلى منزله"
        a = audit(s)
        p = a.attached[0]
        self.assertEqual(s[p.position:p.position+len(p.surface)], p.surface)

    def test_empty_and_invalid(self):
        self.assertEqual(audit("").mentions, ())
        with self.assertRaises(TypeError):
            audit(None)
        with self.assertRaises(ValueError):
            audit("", "")

if __name__ == "__main__":
    unittest.main()
