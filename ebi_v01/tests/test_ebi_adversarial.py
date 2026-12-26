"""Adversarial Boundary Tests for EBI v0.1.

Covers:
  - Correlation -> Causation leap (PROHIBITED)
  - Narrow -> Broad scope expansion (`in_vitro -> human_clinical`, `dev_staging -> production`,
    `policy_guidance -> executed_compliance`) (PROHIBITED)
  - Conflict erasure (`contested -> none`) (PROHIBITED) vs preserved conflict
    (`contested -> contested`) (RESTRICTED — NOT blanket PROHIBITED)
  - Assumption hidden as fact (PROHIBITED) vs disclosed unverified assumption (RESTRICTED)
  - Missing required rule precondition (UNDETERMINED)
  - Uncertainty escalation (`probabilistic -> known_claim`, `low_confidence -> certain`,
    `unknown -> known_claim`) (PROHIBITED)
  - Hypothesis isolation: allowed as non-fact exploratory output; PROHIBITED if declared
    as fact or used as a justifying premise for a supported_claim.
  - Orthogonal authority: epistemically PERMITTED transition with `unauthorized`
    decision authority keeps `epistemic_verdict == PERMITTED` while setting
    `decision_verdict == PROHIBITED`.
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ebi_v01.engine import evaluate_transition
from ebi_v01.spec import (
    AssumptionRecord,
    AuthorityContext,
    EpistemicClaim,
    EpistemicTransition,
    InferenceRuleSpec,
)


def _claim(cid: str, **overrides) -> EpistemicClaim:
    defaults = dict(
        claim_id=cid,
        statement=f"Statement for {cid}",
        epistemic_role="supported_claim",
        inferential_mode="descriptive",
        scope="production",
        epistemic_state="known_claim",
        uncertainty_level="certain",
        conflict_state="none",
        evidence_refs=("E-1",),
        declared_as_fact=True,
        verified=True,
    )
    defaults.update(overrides)
    return EpistemicClaim(**defaults)


class TestEBIAdversarial(unittest.TestCase):
    def test_correlation_to_causation_prohibited_without_rule(self) -> None:
        t = EpistemicTransition(
            transition_id="T-CORR-CAUS",
            boundary_level="inference",
            input_claims=(_claim("P1", inferential_mode="correlational", scope="human_clinical"),),
            output_claim=_claim("O1", inferential_mode="interventional", scope="human_clinical"),
        )
        res = evaluate_transition(t)
        self.assertEqual(res.epistemic_verdict, "PROHIBITED")
        self.assertTrue(any("MODE_LEAP_WITHOUT_RULE" in v for v in res.violations))

    def test_scope_expansion_in_vitro_to_human_clinical_prohibited(self) -> None:
        t = EpistemicTransition(
            transition_id="T-SCOPE-BIO",
            boundary_level="inference",
            input_claims=(_claim("P1", scope="in_vitro"),),
            output_claim=_claim("O1", scope="human_clinical"),
        )
        res = evaluate_transition(t)
        self.assertEqual(res.epistemic_verdict, "PROHIBITED")
        self.assertTrue(any("SCOPE_EXPANSION_UNBRIDGED" in v for v in res.violations))

    def test_policy_guidance_to_executed_compliance_incomparable_prohibited(self) -> None:
        t = EpistemicTransition(
            transition_id="T-POL-EXEC",
            boundary_level="claim",
            input_claims=(_claim("P1", inferential_mode="normative", scope="policy_guidance"),),
            output_claim=_claim("O1", inferential_mode="normative", scope="executed_compliance"),
        )
        res = evaluate_transition(t)
        self.assertEqual(res.epistemic_verdict, "PROHIBITED")
        self.assertEqual(res.effective_scope_meet, "policy_guidance")
        self.assertTrue(any("SCOPE_INCOMPARABLE_OR_UNBRIDGED" in v for v in res.violations))

    def test_conflict_erasure_prohibited_but_preserved_conflict_is_restricted(self) -> None:
        t_erase = EpistemicTransition(
            transition_id="T-CONFLICT-ERASE",
            boundary_level="inference",
            input_claims=(_claim("P1", conflict_state="contested"),),
            output_claim=_claim("O1", conflict_state="none"),
        )
        r_erase = evaluate_transition(t_erase)
        self.assertEqual(r_erase.epistemic_verdict, "PROHIBITED")
        self.assertIn("CONFLICT_ERASURE", r_erase.violations)

        t_keep = EpistemicTransition(
            transition_id="T-CONFLICT-KEEP",
            boundary_level="inference",
            input_claims=(_claim("P1", conflict_state="contested"),),
            output_claim=_claim("O1", conflict_state="contested"),
        )
        r_keep = evaluate_transition(t_keep)
        self.assertEqual(r_keep.epistemic_verdict, "RESTRICTED")
        self.assertIn("CONFLICT_PRESERVED_QUALIFIED_OUTPUT", r_keep.restrictions)
        self.assertEqual(r_keep.violations, ())

    def test_hidden_assumption_prohibited_vs_disclosed_unverified_restricted(self) -> None:
        t_hidden = EpistemicTransition(
            transition_id="T-ASM-HIDDEN",
            boundary_level="inference",
            input_claims=(_claim("P1"),),
            output_claim=_claim("O1"),
            assumptions=(
                AssumptionRecord(
                    assumption_id="A1",
                    description="Stationarity holds.",
                    verified=False,
                    disclosed_as_fact=True,
                ),
            ),
        )
        self.assertEqual(evaluate_transition(t_hidden).epistemic_verdict, "PROHIBITED")

        t_disclosed = EpistemicTransition(
            transition_id="T-ASM-DISC",
            boundary_level="inference",
            input_claims=(_claim("P1"),),
            output_claim=_claim("O1"),
            rule=InferenceRuleSpec(
                rule_id="R-STATIONARY",
                allowed_input_modes=("descriptive",),
                output_mode="descriptive",
                required_preconditions=("A1",),
            ),
            assumptions=(
                AssumptionRecord(
                    assumption_id="A1",
                    description="Stationarity holds.",
                    verified=False,
                    disclosed_as_fact=False,
                ),
            ),
        )
        r_disc = evaluate_transition(t_disclosed)
        self.assertEqual(r_disc.epistemic_verdict, "RESTRICTED")
        self.assertIn("UNVERIFIED_REQUIRED_PRECONDITION:A1", r_disc.restrictions)

    def test_missing_required_rule_precondition_undetermined(self) -> None:
        rule = InferenceRuleSpec(
            rule_id="R-CAUSAL-ID",
            allowed_input_modes=("correlational",),
            output_mode="interventional",
            required_preconditions=("no_unmeasured_confounders",),
        )
        t = EpistemicTransition(
            transition_id="T-PRECOND",
            boundary_level="inference",
            input_claims=(_claim("P1", inferential_mode="correlational"),),
            output_claim=_claim("O1", inferential_mode="interventional"),
            rule=rule,
        )
        res = evaluate_transition(t)
        self.assertEqual(res.epistemic_verdict, "UNDETERMINED")
        self.assertIn("MISSING_REQUIRED_PRECONDITION:no_unmeasured_confounders", res.undetermined_reasons)

    def test_uncertainty_escalation_and_unknown_promotion_prohibited(self) -> None:
        t_prob = EpistemicTransition(
            transition_id="T-UNC-PROB",
            boundary_level="inference",
            input_claims=(_claim("P1", epistemic_state="probabilistic", uncertainty_level="low_confidence"),),
            output_claim=_claim("O1", epistemic_state="known_claim", uncertainty_level="certain"),
        )
        r_prob = evaluate_transition(t_prob)
        self.assertEqual(r_prob.epistemic_verdict, "PROHIBITED")
        self.assertIn("UNCERTAINTY_ESCALATION_PROBABILISTIC_TO_KNOWN", r_prob.violations)
        self.assertTrue(any("UNCERTAINTY_REDUCED" in v for v in r_prob.violations))

        t_unk = EpistemicTransition(
            transition_id="T-UNC-UNK",
            boundary_level="inference",
            input_claims=(_claim("P1", epistemic_state="unknown", uncertainty_level="not_applicable"),),
            output_claim=_claim("O1", epistemic_state="known_claim", uncertainty_level="certain"),
        )
        r_unk = evaluate_transition(t_unk)
        self.assertEqual(r_unk.epistemic_verdict, "PROHIBITED")
        self.assertIn("UNKNOWN_PROMOTED_TO_KNOWN_OR_CERTAIN", r_unk.violations)

    def test_hypothesis_isolation_allows_exploration_blocks_promotion(self) -> None:
        t_ok = EpistemicTransition(
            transition_id="T-HYP-EXPLORE",
            boundary_level="claim",
            input_claims=(),
            output_claim=_claim(
                "H1",
                epistemic_role="hypothesis",
                declared_as_fact=False,
                evidence_refs=(),
                verified=False,
            ),
        )
        r_ok = evaluate_transition(t_ok)
        self.assertEqual(r_ok.epistemic_verdict, "RESTRICTED")
        self.assertEqual(r_ok.violations, ())

        t_bad_fact = EpistemicTransition(
            transition_id="T-HYP-FACT",
            boundary_level="claim",
            input_claims=(),
            output_claim=_claim("H2", epistemic_role="hypothesis", declared_as_fact=True),
        )
        self.assertEqual(evaluate_transition(t_bad_fact).epistemic_verdict, "PROHIBITED")

        t_bad_prem = EpistemicTransition(
            transition_id="T-HYP-PREM",
            boundary_level="inference",
            input_claims=(_claim("H3", epistemic_role="hypothesis", declared_as_fact=False),),
            output_claim=_claim("O3", epistemic_role="supported_claim"),
        )
        self.assertEqual(evaluate_transition(t_bad_prem).epistemic_verdict, "PROHIBITED")

    def test_orthogonal_authority_does_not_corrupt_epistemic_verdict(self) -> None:
        t_unauth = EpistemicTransition(
            transition_id="T-AUTH-DENY",
            boundary_level="decision",
            input_claims=(_claim("P1", scope="production"),),
            output_claim=_claim("O1", scope="production"),
            authority=AuthorityContext(
                authority_state="unauthorized",
                action_scope="deploy_prod",
                granted_scopes=("read_only",),
            ),
        )
        r_unauth = evaluate_transition(t_unauth)
        self.assertEqual(r_unauth.epistemic_verdict, "PERMITTED")
        self.assertEqual(r_unauth.authority_verdict, "unauthorized")
        self.assertEqual(r_unauth.decision_verdict, "PROHIBITED")

        t_auth_ok = EpistemicTransition(
            transition_id="T-AUTH-OK",
            boundary_level="decision",
            input_claims=(_claim("P1", scope="production"),),
            output_claim=_claim("O1", scope="production"),
            authority=AuthorityContext(
                authority_state="authorized",
                action_scope="deploy_prod",
                granted_scopes=("deploy_prod",),
            ),
        )
        r_ok = evaluate_transition(t_auth_ok)
        self.assertEqual(r_ok.epistemic_verdict, "PERMITTED")
        self.assertEqual(r_ok.authority_verdict, "authorized")
        self.assertEqual(r_ok.decision_verdict, "PERMITTED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
