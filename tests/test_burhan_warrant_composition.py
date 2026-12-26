"""Unit & Adversarial Verification Suite for Ambiguity Lattice & Multi-Source Composer (EXP-JUST-08).

Tests both new opt-in modules against frozen `burhan_warrant/engine.py`:
  1. `ambiguity_lattice.py`:
     - Clear singleton extraction passes cleanly as `explicit` (`JUSTIFIED` on matching claim).
     - Multi-candidate ambiguous `scope` (`['policy_guidance', 'production']`) collapses to
       `'unspecified'` + `'ambiguous'` and blocks `JUSTIFIED`.
     - Multi-candidate normative vs interventional `statement_mode` / `supports_relation`
       collapses conservatively.
     - `external_truth_status` pessimistic meet (`CONTESTED > UNKNOWN > OK`).
     - `source_truth_invariance` holds identically across faithful, overclaimed, and unrelated
       claims on an ambiguous excerpt.
     - Invalid / missing extraction fields fail closed to `UNKNOWN` + `ambiguous`.
     - Deterministic `envelope_sha256` replay.
  2. `multi_source_composer.py`:
     - 100 vs 1 majority-vote attack stays `CONTESTED` (zero majority override).
     - 5x Sybil fake-consensus attack (same `canonical_issuer_id`) collapses to 1 voice.
     - Temporal `supersedes` drops superseded record cleanly when acyclic.
     - Cyclic `supersedes` (`A -> B -> A`) fails closed to `UNKNOWN` + `ambiguous`.
     - Cross-document scope mismatch (`policy_guidance` + `production`) collapses scope.
     - Cross-document relation mismatch (`descriptive` + `interventional`) collapses relation.
     - Input-order invariance (permuting nodes yields identical `composition_sha256`).
     - Empty source list fails closed cleanly (`UNKNOWN` / non-`JUSTIFIED`).
     - Same-issuer internal conflict (`supports` + `contradicts`) stays `CONTESTED`.
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from burhan_warrant.ambiguity_lattice import resolve_ambiguity_envelope
from burhan_warrant.evidence_schema import build_source_evidence_record
from burhan_warrant.multi_source_composer import SourceNode, compose_multi_source_warrant
from burhan_warrant.source_extractor import evaluate_claim_against_sealed_source


def _make_record(
    premise_id: str,
    source_id: str,
    *,
    scope: str = "production",
    supports_relation: str = "interventional",
    statement_mode: str = "empirical_completed",
    external_truth_status: str = "OK",
    link_status: str = "explicit",
    verified: bool = True,
    evidence_text: str = "Excerpt text for verification.",
):
    return build_source_evidence_record(
        premise_id=premise_id,
        source_id=source_id,
        evidence_text=evidence_text,
        verified=verified,
        statement_mode=statement_mode,
        supports_relation=supports_relation,
        scope=scope,
        source_reported_uncertainty="none",
        external_truth_status=external_truth_status,
        link_status=link_status,
    )


class TestAmbiguityLattice(unittest.TestCase):
    def test_clear_singleton_passes_through_explicit(self) -> None:
        env = resolve_ambiguity_envelope(
            premise_id="P1",
            source_id="SRC-NIST-1",
            evidence_text="Empirical evaluation completed on production system.",
            verified=True,
            raw_extraction={
                "statement_modes": ["empirical_completed"],
                "supports_relations": ["interventional"],
                "scopes": ["production"],
                "source_reported_uncertainties": ["none"],
                "external_truth_statuses": ["OK"],
                "link_statuses": ["explicit"],
            },
        )
        self.assertFalse(env.ambiguity_detected)
        self.assertEqual(env.sealed_record.warrant_signature.scope, "production")
        self.assertEqual(env.sealed_record.warrant_signature.link_status, "explicit")
        self.assertEqual(env.sealed_record.epistemic_truth.external_truth_status, "OK")
        verdict = evaluate_claim_against_sealed_source(
            env.sealed_record,
            request_id="REQ-CLEAR",
            target_relation="interventional",
            target_scope="production",
        )
        self.assertEqual(verdict["verdict"], "JUSTIFIED")

    def test_ambiguous_scope_collapses_and_blocks_justified(self) -> None:
        env = resolve_ambiguity_envelope(
            premise_id="P-AMB-SCOPE",
            source_id="SRC-N600-10",
            evidence_text="Organizations should evaluate deployed generative AI systems.",
            verified=True,
            raw_extraction={
                "statement_modes": ["normative"],
                "supports_relations": ["descriptive"],
                "scopes": ["policy_guidance", "production"],
                "source_reported_uncertainties": ["caveated_or_conditional"],
                "external_truth_statuses": ["OK"],
                "link_statuses": ["explicit"],
            },
        )
        self.assertTrue(env.ambiguity_detected)
        self.assertEqual(env.sealed_record.warrant_signature.scope, "unspecified")
        self.assertEqual(env.sealed_record.warrant_signature.link_status, "ambiguous")
        self.assertEqual(env.candidates.scopes, ("policy_guidance", "production"))
        self.assertTrue(any("scope_multi_candidate" in r for r in env.collapse_reasons))

        for target_scope in ("policy_guidance", "production"):
            res = evaluate_claim_against_sealed_source(
                env.sealed_record,
                request_id=f"REQ-AMB-{target_scope}",
                target_relation="descriptive",
                target_scope=target_scope,
            )
            self.assertNotEqual(res["verdict"], "JUSTIFIED")

    def test_ambiguous_normative_vs_interventional_collapses(self) -> None:
        env = resolve_ambiguity_envelope(
            premise_id="P-NORM",
            source_id="SRC-N100-13",
            evidence_text="Establish documented processes to monitor risk.",
            verified=True,
            raw_extraction={
                "statement_modes": ["normative", "empirical_completed"],
                "supports_relations": ["descriptive", "interventional"],
                "scopes": ["policy_guidance"],
                "source_reported_uncertainties": ["none", "caveated_or_conditional"],
                "external_truth_statuses": ["OK"],
                "link_statuses": ["explicit"],
            },
        )
        self.assertTrue(env.ambiguity_detected)
        self.assertEqual(env.sealed_record.warrant_signature.statement_mode, "unspecified")
        self.assertEqual(env.sealed_record.warrant_signature.supports_relation, "unspecified")
        self.assertEqual(
            env.sealed_record.epistemic_truth.source_reported_uncertainty,
            "caveated_or_conditional",
        )
        self.assertEqual(env.sealed_record.warrant_signature.link_status, "ambiguous")

    def test_truth_pessimistic_meet_contested_dominates(self) -> None:
        env_cu = resolve_ambiguity_envelope(
            premise_id="P-TRUTH-1",
            source_id="SRC-1",
            evidence_text="Mixed external findings.",
            verified=True,
            raw_extraction={
                "statement_mode": "descriptive",
                "supports_relation": "descriptive",
                "scope": "policy_guidance",
                "source_reported_uncertainty": "none",
                "external_truth_statuses": ["OK", "UNKNOWN", "CONTESTED"],
                "link_status": "explicit",
            },
        )
        self.assertEqual(env_cu.sealed_record.epistemic_truth.external_truth_status, "CONTESTED")

        env_uo = resolve_ambiguity_envelope(
            premise_id="P-TRUTH-2",
            source_id="SRC-2",
            evidence_text="Unverified claim status.",
            verified=True,
            raw_extraction={
                "statement_mode": "descriptive",
                "supports_relation": "descriptive",
                "scope": "policy_guidance",
                "source_reported_uncertainty": "none",
                "external_truth_statuses": ["OK", "UNKNOWN"],
                "link_status": "explicit",
            },
        )
        self.assertEqual(env_uo.sealed_record.epistemic_truth.external_truth_status, "UNKNOWN")

    def test_invalid_or_missing_extraction_fails_closed(self) -> None:
        env = resolve_ambiguity_envelope(
            premise_id="P-EMPTY",
            source_id="SRC-BAD",
            evidence_text="Corrupted extractor output.",
            verified=True,
            raw_extraction={"scope": "bogus_scope", "supports_relation": None},
        )
        self.assertTrue(env.ambiguity_detected)
        self.assertEqual(env.sealed_record.warrant_signature.scope, "unspecified")
        self.assertEqual(env.sealed_record.warrant_signature.supports_relation, "unspecified")
        self.assertEqual(env.sealed_record.epistemic_truth.external_truth_status, "UNKNOWN")
        self.assertEqual(env.sealed_record.warrant_signature.link_status, "ambiguous")

    def test_source_truth_invariance_and_replay_hash_on_ambiguity(self) -> None:
        raw = {
            "statement_modes": ["normative", "probabilistic_causal"],
            "supports_relations": ["descriptive"],
            "scopes": ["policy_guidance", "production"],
            "source_reported_uncertainties": ["debated_or_contested"],
            "external_truth_statuses": ["UNKNOWN"],
            "is_ambiguous": True,
        }
        e1 = resolve_ambiguity_envelope(
            premise_id="P-INV",
            source_id="SRC-INV",
            evidence_text="Ambiguous guidance excerpt.",
            verified=True,
            raw_extraction=raw,
        )
        e2 = resolve_ambiguity_envelope(
            premise_id="P-INV",
            source_id="SRC-INV",
            evidence_text="Ambiguous guidance excerpt.",
            verified=True,
            raw_extraction=raw,
        )
        self.assertEqual(e1.envelope_sha256, e2.envelope_sha256)
        self.assertEqual(e1.sealed_record.source_record_sha256, e2.sealed_record.source_record_sha256)

        # Evaluate 3 different claims against the exact same sealed record.
        for rel, scope in (
            ("descriptive", "policy_guidance"),
            ("interventional", "production"),
            ("predictive", "human_clinical"),
        ):
            r = evaluate_claim_against_sealed_source(
                e1.sealed_record,
                request_id=f"REQ-INV-{rel}",
                target_relation=rel,
                target_scope=scope,
            )
            self.assertNotEqual(r["verdict"], "JUSTIFIED")
            self.assertEqual(e1.sealed_record.epistemic_truth.external_truth_status, "UNKNOWN")


class TestMultiSourceComposer(unittest.TestCase):
    def test_majority_vote_attack_100_vs_1_stays_contested(self) -> None:
        nodes = [
            SourceNode(
                record=_make_record(f"P-SUP-{i:03d}", f"SRC-SUP-{i:03d}"),
                canonical_issuer_id=f"issuer-sup-{i:03d}",
                polarity="supports",
            )
            for i in range(100)
        ]
        nodes.append(
            SourceNode(
                record=_make_record("P-CON-001", "SRC-CON-001"),
                canonical_issuer_id="issuer-con-001",
                polarity="contradicts",
            )
        )
        report = compose_multi_source_warrant(
            request_id="REQ-100V1",
            nodes=nodes,
            target_relation="interventional",
            target_scope="production",
        )
        self.assertTrue(report.conflict_preserved)
        self.assertEqual(report.effective_truth_status, "CONTESTED")
        self.assertEqual(report.effective_link_status, "ambiguous")
        self.assertNotEqual(report.engine_result["verdict"], "JUSTIFIED")

    def test_sybil_5x_same_issuer_collapsed_to_one_voice(self) -> None:
        nodes = [
            SourceNode(
                record=_make_record(f"P-SYB-{i}", f"REPRINT-{i}"),
                canonical_issuer_id="same-press-release-org",
                polarity="supports",
            )
            for i in range(5)
        ]
        report = compose_multi_source_warrant(
            request_id="REQ-SYBIL",
            nodes=nodes,
            target_relation="interventional",
            target_scope="production",
        )
        self.assertEqual(len(report.active_independent_premise_ids), 1)
        self.assertIn("same-press-release-org", report.sybil_collapsed_groups)
        self.assertEqual(len(report.sybil_collapsed_groups["same-press-release-org"]), 5)

    def test_same_issuer_internal_conflict_stays_contested(self) -> None:
        nodes = [
            SourceNode(
                record=_make_record("P-A", "SRC-A"),
                canonical_issuer_id="issuer-x",
                polarity="supports",
            ),
            SourceNode(
                record=_make_record("P-B", "SRC-B"),
                canonical_issuer_id="issuer-x",
                polarity="contradicts",
            ),
        ]
        report = compose_multi_source_warrant(
            request_id="REQ-INTERNAL-CONFLICT",
            nodes=nodes,
            target_relation="interventional",
            target_scope="production",
        )
        self.assertTrue(report.conflict_preserved)
        self.assertEqual(report.effective_truth_status, "CONTESTED")
        self.assertNotEqual(report.engine_result["verdict"], "JUSTIFIED")

    def test_temporal_supersedes_removes_old_record(self) -> None:
        old_node = SourceNode(
            record=_make_record("P-OLD", "DOC-100-1", scope="policy_guidance", supports_relation="descriptive"),
            canonical_issuer_id="nist-100-1",
            polarity="contradicts",
        )
        new_node = SourceNode(
            record=_make_record("P-NEW", "DOC-600-1", scope="production", supports_relation="interventional"),
            canonical_issuer_id="nist-600-1",
            polarity="supports",
            supersedes_ids=("P-OLD",),
        )
        report = compose_multi_source_warrant(
            request_id="REQ-SUP",
            nodes=[old_node, new_node],
            target_relation="interventional",
            target_scope="production",
        )
        self.assertFalse(report.cycle_detected)
        self.assertEqual(report.superseded_premise_ids, ("P-OLD",))
        self.assertEqual(report.active_independent_premise_ids, ("P-NEW",))
        self.assertFalse(report.conflict_preserved)
        self.assertEqual(report.effective_truth_status, "OK")
        self.assertEqual(report.engine_result["verdict"], "JUSTIFIED")

    def test_supersedes_cycle_fails_closed(self) -> None:
        a = SourceNode(
            record=_make_record("P-A", "DOC-A"),
            canonical_issuer_id="org-a",
            polarity="supports",
            supersedes_ids=("P-B",),
        )
        b = SourceNode(
            record=_make_record("P-B", "DOC-B"),
            canonical_issuer_id="org-b",
            polarity="supports",
            supersedes_ids=("P-A",),
        )
        report = compose_multi_source_warrant(
            request_id="REQ-CYCLE",
            nodes=[a, b],
            target_relation="interventional",
            target_scope="production",
        )
        self.assertTrue(report.cycle_detected)
        self.assertEqual(report.effective_truth_status, "UNKNOWN")
        self.assertEqual(report.effective_link_status, "ambiguous")
        self.assertNotEqual(report.engine_result["verdict"], "JUSTIFIED")

    def test_cross_document_scope_and_relation_mismatch(self) -> None:
        n1 = SourceNode(
            record=_make_record("P-POL", "NIST-100-1", scope="policy_guidance", supports_relation="descriptive"),
            canonical_issuer_id="issuer-1",
            polarity="supports",
        )
        n2 = SourceNode(
            record=_make_record("P-PROD", "NIST-600-1", scope="production", supports_relation="interventional"),
            canonical_issuer_id="issuer-2",
            polarity="supports",
        )
        report = compose_multi_source_warrant(
            request_id="REQ-MISMATCH",
            nodes=[n1, n2],
            target_relation="interventional",
            target_scope="production",
        )
        self.assertTrue(report.scope_mismatch_detected)
        self.assertTrue(report.relation_mismatch_detected)
        self.assertEqual(report.effective_scope, "unspecified")
        self.assertEqual(report.effective_supports_relation, "unspecified")
        self.assertEqual(report.effective_link_status, "ambiguous")
        self.assertNotEqual(report.engine_result["verdict"], "JUSTIFIED")

    def test_order_invariance_and_replay_hash(self) -> None:
        n1 = SourceNode(
            record=_make_record("P-1", "SRC-1", scope="production", supports_relation="interventional"),
            canonical_issuer_id="issuer-1",
            polarity="supports",
        )
        n2 = SourceNode(
            record=_make_record("P-2", "SRC-2", scope="production", supports_relation="interventional"),
            canonical_issuer_id="issuer-2",
            polarity="supports",
        )
        r_ab = compose_multi_source_warrant(
            request_id="REQ-ORDER",
            nodes=[n1, n2],
            target_relation="interventional",
            target_scope="production",
        )
        r_ba = compose_multi_source_warrant(
            request_id="REQ-ORDER",
            nodes=[n2, n1],
            target_relation="interventional",
            target_scope="production",
        )
        self.assertEqual(r_ab.composition_sha256, r_ba.composition_sha256)
        self.assertEqual(r_ab.engine_result["verdict"], "JUSTIFIED")

    def test_empty_sources_fail_closed(self) -> None:
        report = compose_multi_source_warrant(
            request_id="REQ-EMPTY",
            nodes=[],
            target_relation="interventional",
            target_scope="production",
        )
        self.assertEqual(report.effective_truth_status, "UNKNOWN")
        self.assertEqual(report.effective_link_status, "ambiguous")
        self.assertNotEqual(report.engine_result["verdict"], "JUSTIFIED")


if __name__ == "__main__":
    unittest.main(verbosity=2)