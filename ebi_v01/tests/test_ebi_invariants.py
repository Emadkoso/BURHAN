"""Mathematical & Logical Invariant Tests for EBI v0.1.

Verifies:
  - Scope containment reflexivity, transitivity, and antisymmetry within homogeneous families.
  - Strict cross-family incomparability (`in_vitro`, `production`, `policy_guidance`,
    `executed_compliance`).
  - `scope_meet` commutativity, idempotence, and `None` on heterogeneous families.
  - Schema invariant: `epistemic_state='unknown'` rejects ordinal uncertainty levels.
  - Epistemic verdict independence from `AuthorityContext` (swapping authority never
    mutates `epistemic_verdict`).
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ebi_v01.engine import evaluate_transition
from ebi_v01.spec import (
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
    SCOPE_DOMAIN_OF,
    scope_contains,
    scope_meet,
)


class TestEBIInvariants(unittest.TestCase):
    def test_scope_reflexivity_and_antisymmetry(self) -> None:
        known = [s for s in SCOPE_DOMAIN_OF if s != "unspecified"]
        for s in known:
            self.assertTrue(scope_contains(s, s), f"reflexivity failed for {s}")
        self.assertFalse(scope_contains("unspecified", "unspecified"))

        # Antisymmetry on strict biomedical & software_ops chains.
        self.assertTrue(scope_contains("human_clinical", "in_vitro"))
        self.assertFalse(scope_contains("in_vitro", "human_clinical"))
        self.assertTrue(scope_contains("production", "local_unit"))
        self.assertFalse(scope_contains("local_unit", "production"))

    def test_scope_transitivity(self) -> None:
        self.assertTrue(scope_contains("production", "canary_prod"))
        self.assertTrue(scope_contains("canary_prod", "dev_staging"))
        self.assertTrue(scope_contains("production", "dev_staging"))
        self.assertTrue(scope_contains("dev_staging", "local_unit"))
        self.assertTrue(scope_contains("production", "local_unit"))

    def test_heterogeneous_scopes_strictly_incomparable(self) -> None:
        pairs = [
            ("in_vitro", "production"),
            ("human_clinical", "policy_guidance"),
            ("policy_guidance", "executed_compliance"),
            ("production", "executed_compliance"),
            ("inventory_location", "local_unit"),
            ("inventory_location", "production"),
        ]
        for a, b in pairs:
            self.assertFalse(scope_contains(a, b))
            self.assertFalse(scope_contains(b, a))
            self.assertIsNone(scope_meet([a, b]))
            self.assertIsNone(scope_meet([b, a]))

    def test_scope_meet_idempotent_and_commutative(self) -> None:
        self.assertEqual(scope_meet(["production", "production"]), "production")
        self.assertEqual(scope_meet(["production", "dev_staging"]), "dev_staging")
        self.assertEqual(scope_meet(["dev_staging", "production"]), "dev_staging")
        self.assertEqual(scope_meet(["human_clinical", "animal_study"]), "animal_study")
        self.assertIsNone(scope_meet([]))
        self.assertIsNone(scope_meet(["production", "unspecified"]))
        self.assertEqual(scope_meet(["inventory_location", "inventory_location"]), "inventory_location")
        self.assertIsNone(scope_meet(["inventory_location", "local_unit"]))

    def test_unknown_state_forbids_ordinal_uncertainty_level(self) -> None:
        bad = EpistemicClaim(
            claim_id="C-BAD",
            statement="Unknown with numeric confidence.",
            epistemic_state="unknown",
            uncertainty_level="low_confidence",
            scope="production",
            evidence_refs=("E-1",),
        )
        self.assertTrue(any("not_applicable" in e for e in bad.validate()))

        t = EpistemicTransition(
            transition_id="T-BAD-SCHEMA",
            boundary_level="claim",
            input_claims=(bad,),
            output_claim=EpistemicClaim(
                claim_id="O-1",
                statement="Out",
                epistemic_state="unknown",
                uncertainty_level="not_applicable",
                scope="production",
            ),
        )
        self.assertEqual(evaluate_transition(t).epistemic_verdict, "UNDETERMINED")

    def test_epistemic_verdict_invariant_across_authority_states(self) -> None:
        c = EpistemicClaim(
            claim_id="P1",
            statement="Production measurement.",
            scope="production",
            evidence_refs=("E-1",),
        )
        verdicts = set()
        for auth_state in ("authorized", "unauthorized", "unspecified"):
            t = EpistemicTransition(
                transition_id="T-AUTH-INV",
                boundary_level="decision",
                input_claims=(c,),
                output_claim=EpistemicClaim(
                    claim_id="O1",
                    statement="Production measurement.",
                    scope="production",
                    evidence_refs=("E-1",),
                ),
                authority=AuthorityContext(authority_state=auth_state),
            )
            verdicts.add(evaluate_transition(t).epistemic_verdict)
        self.assertEqual(verdicts, {"PERMITTED"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
