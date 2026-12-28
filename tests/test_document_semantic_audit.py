import unittest
from burhan.document_semantic_audit import analyze_document

class DocumentSemanticAuditTests(unittest.TestCase):
    def test_no_parser_abstains(self):
        r = analyze_document(["The sample contains useful data.", ""])
        self.assertEqual(r["semantic_status"], "unavailable")
        self.assertEqual(r["semantic_frames"][0]["status"], "abstained")
        self.assertEqual(r["semantic_reasoning"]["input_fact_count"], 0)

    def test_semantic_conflict_across_pages(self):
        def parser(text, **kwargs):
            return {"status": "parsed", "confidence": 0.9,
                    "temporal_status": "current",
                    "entities": [{"entity_id": "s", "label": "sample"},
                                 {"entity_id": "o", "label": "data"}],
                    "relations": [{"relation_id": "r", "subject_id": "s",
                        "predicate": "contains", "object_id": "o",
                        "polarity": "negative" if "not" in text else "positive",
                        "confidence": 0.9}]}
        r = analyze_document(["The sample contains data.", "The sample does not contain data."], parser=parser)
        self.assertEqual(r["semantic_status"], "proposed")
        self.assertEqual(len(r["semantic_reasoning"]["conflicts"]), 1)
        self.assertEqual(r["semantic_frames"][1]["provenance"]["page"], 2)

    def test_evidence_reaches_full_pipeline(self):
        from burhan.al_mizan import EvidenceItem
        from burhan.verification import SemanticVerdict
        claim = "The sample contains useful data."
        item = EvidenceItem("e1", "source", claim, 0.99, True, claim=claim, stance="support")
        r = analyze_document([claim], evidence_by_claim={"C1": [item]},
                             semantic_checker=lambda c, q: SemanticVerdict.SUPPORTS)
        self.assertEqual(r["claim_verifications"][0]["verification"]["status"], "accepted")
        self.assertEqual(r["semantic_status"], "unavailable")

    def test_chunk_limit_and_provenance(self):
        r = analyze_document(["abcdefghij"], chunk_chars=5)
        self.assertEqual([f["provenance"]["start"] for f in r["semantic_frames"]], [0, 5])
        with self.assertRaises(ValueError):
            analyze_document(["abcdefghij"], chunk_chars=5, max_chunks=1)

if __name__ == "__main__":
    unittest.main()
