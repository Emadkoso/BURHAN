import unittest
from burhan.document_audit import audit_pages

class DocumentAuditTests(unittest.TestCase):
    def test_candidates_and_conflict(self):
        pages = ["The reactor produces useful energy.", "The reactor does not produce useful energy."]
        # Inflection is not normalized: use identical content tokens for lexical baseline.
        pages = ["The reactor can produce useful energy.", "The reactor can not produce useful energy."]
        result = audit_pages(pages)
        self.assertEqual(len(result["claims"]), 2)
        self.assertEqual(len(result["conflicts"]), 1)
        self.assertTrue(result["conflicts"][0]["requires_review"])
        self.assertEqual(result["evidence_status"], "not_verified")

    def test_offsets_and_empty_page(self):
        pages = ["  The sample contains useful data [12].", ""]
        result = audit_pages(pages)
        claim = result["claims"][0]
        self.assertEqual(pages[0][claim["start"]:claim["end"]], claim["text"])
        self.assertEqual(claim["citations"], ("[12]",))
        self.assertEqual(result["pages"][1]["status"], "no_text")

    def test_limits(self):
        with self.assertRaises(ValueError):
            audit_pages(["This is a first claim. This is a second claim."], max_claims=1)
        with self.assertRaises(TypeError):
            audit_pages("not a page list")

    def test_question_not_assertion(self):
        self.assertEqual(audit_pages(["Is the reactor producing energy?"])["claims"], [])

if __name__ == "__main__":
    unittest.main()
