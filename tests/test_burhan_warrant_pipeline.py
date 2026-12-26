"""Integration tests for unified taxonomy, SourceEvidenceRecord, and blind source extractor."""

from __future__ import annotations

import inspect
import json
import unittest
from dataclasses import FrozenInstanceError

from burhan_warrant import engine as warrant_engine
from burhan_warrant.evidence_schema import build_source_evidence_record
from burhan_warrant.source_extractor import (
    evaluate_claim_against_sealed_source,
    extract_blind_source_record,
)
from burhan_warrant.taxonomy import (
    EXTERNAL_TRUTH_STATUS,
    LINK_STATUS,
    SCOPES,
    SUPPORTS_RELATIONS,
)


class TestBurhanWarrantPipelineIntegration(unittest.TestCase):
    def test_taxonomy_matches_covenant_abi_v1(self) -> None:
        self.assertEqual(SUPPORTS_RELATIONS, warrant_engine.ALLOWED_RELATIONS)
        self.assertEqual(EXTERNAL_TRUTH_STATUS, warrant_engine.ALLOWED_UPSTREAM_STATUS)
        self.assertEqual(LINK_STATUS, warrant_engine.ALLOWED_LINK_STATUS)
        self.assertIn("policy_guidance", SCOPES)

    def test_blind_extractor_signature_forbids_target_claim(self) -> None:
        sig = inspect.signature(extract_blind_source_record)
        self.assertNotIn("target_claim", sig.parameters)
        self.assertNotIn("target_relation", sig.parameters)
        self.assertNotIn("target_scope", sig.parameters)

    def test_source_record_is_immutable_and_separates_blocks(self) -> None:
        rec = build_source_evidence_record(
            premise_id="P-N100-19",
            source_id="NIST.AI.100-1.pdf p.17",
            evidence_text="Characteristics of trustworthy AI systems include valid and reliable.",
            verified=True,
            statement_mode="descriptive",
            supports_relation="descriptive",
            scope="policy_guidance",
            source_reported_uncertainty="none",
            external_truth_status="OK",
            link_status="explicit",
        )
        with self.assertRaises(FrozenInstanceError):
            rec.premise_id = "TAMPERED"  # type: ignore[misc]
        with self.assertRaises(FrozenInstanceError):
            rec.epistemic_truth.external_truth_status = "CONTESTED"  # type: ignore[misc]

    def test_fail_closed_on_invalid_extractor_output(self) -> None:
        rec = extract_blind_source_record(
            premise_id="P-BAD",
            source_id="bad_source",
            evidence_text="Ambiguous passage.",
            verified=False,
            extractor_fn=lambda _s, _t: {
                "statement_mode": "made_up",
                "supports_relation": "bogus",
                "scope": "unspecified",
                "source_reported_uncertainty": "invalid",
                "external_truth_status": "CERTIFIED",
                "link_status": "explicit",
            },
        )
        self.assertEqual(rec.warrant_signature.link_status, "ambiguous")
        self.assertEqual(rec.epistemic_truth.external_truth_status, "UNKNOWN")
        out = evaluate_claim_against_sealed_source(
            rec,
            request_id="REQ-BAD",
            target_relation="interventional",
            target_scope="production",
        )
        self.assertEqual(out["verdict"], "UNDERDETERMINED")
        self.assertIs(out["validity_bounds"]["world_verified_promotion"], False)

    def test_same_sealed_source_accepts_faithful_and_blocks_overclaim(self) -> None:
        rec = extract_blind_source_record(
            premise_id="P-GV61",
            source_id="NIST.AI.100-1.pdf p.29",
            evidence_text="GOVERN 6.1: Policies and procedures address third-party AI risks.",
            verified=True,
            extractor_fn=lambda _s, _t: {
                "statement_mode": "descriptive",
                "supports_relation": "descriptive",
                "scope": "policy_guidance",
                "source_reported_uncertainty": "none",
                "external_truth_status": "OK",
                "link_status": "explicit",
            },
        )
        faithful = evaluate_claim_against_sealed_source(
            rec, request_id="F1", target_relation="descriptive", target_scope="policy_guidance"
        )
        overclaim = evaluate_claim_against_sealed_source(
            rec, request_id="O1", target_relation="interventional", target_scope="production"
        )
        self.assertEqual(faithful["verdict"], "JUSTIFIED")
        self.assertEqual(overclaim["verdict"], "INSUFFICIENT_WARRANT")
        self.assertIs(faithful["validity_bounds"]["world_verified_promotion"], False)
        self.assertIs(overclaim["validity_bounds"]["world_verified_promotion"], False)
        # Replay determinism check
        faithful_2 = evaluate_claim_against_sealed_source(
            rec, request_id="F1", target_relation="descriptive", target_scope="policy_guidance"
        )
        self.assertEqual(json.dumps(faithful, sort_keys=True), json.dumps(faithful_2, sort_keys=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
